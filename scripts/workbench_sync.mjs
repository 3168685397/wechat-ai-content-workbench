import fs from "node:fs/promises";
import path from "node:path";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

function getArg(name, fallback = "") {
  const index = process.argv.indexOf(name);
  if (index === -1 || index + 1 >= process.argv.length) {
    return fallback;
  }
  return process.argv[index + 1];
}

const workbookPath = getArg("--workbook", "公众号AI内容工作台.xlsx");
const mode = getArg("--mode", "inspect");
const titleCsvPath = getArg("--title-csv", "data\\title_experiments.csv");
const outlineCsvPath = getArg("--outline-csv", "data\\content_outlines.csv");
const qaDir = getArg("--qa-dir", "reports\\workbench_sync_qa");

const input = await FileBlob.load(workbookPath);
const workbook = await SpreadsheetFile.importXlsx(input);

function parseCsv(text) {
  const clean = text.charCodeAt(0) === 0xfeff ? text.slice(1) : text;
  const rows = [];
  let row = [];
  let field = "";
  let inQuotes = false;

  for (let i = 0; i < clean.length; i += 1) {
    const char = clean[i];
    const next = clean[i + 1];
    if (char === '"') {
      if (inQuotes && next === '"') {
        field += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (char === "," && !inQuotes) {
      row.push(field);
      field = "";
    } else if ((char === "\n" || char === "\r") && !inQuotes) {
      if (char === "\r" && next === "\n") {
        i += 1;
      }
      row.push(field);
      if (row.some((value) => value !== "")) {
        rows.push(row);
      }
      row = [];
      field = "";
    } else {
      field += char;
    }
  }

  if (field !== "" || row.length > 0) {
    row.push(field);
    if (row.some((value) => value !== "")) {
      rows.push(row);
    }
  }

  if (rows.length === 0) {
    return [];
  }
  const headers = rows[0];
  return rows.slice(1).map((values) => Object.fromEntries(headers.map((header, index) => [header, values[index] ?? ""])));
}

async function readCsv(filePath) {
  const text = await fs.readFile(filePath, "utf8");
  return parseCsv(text);
}

function colName(index) {
  let name = "";
  index += 1;
  while (index > 0) {
    const remainder = (index - 1) % 26;
    name = String.fromCharCode(65 + remainder) + name;
    index = Math.floor((index - 1) / 26);
  }
  return name;
}

function a1Range(startRow, startCol, rowCount, colCount) {
  const start = `${colName(startCol)}${startRow}`;
  const end = `${colName(startCol + colCount - 1)}${startRow + rowCount - 1}`;
  return `${start}:${end}`;
}

function findAppendRow(values, minRow, keyCol) {
  let last = minRow - 1;
  values.forEach((row, index) => {
    const rowNumber = index + 1;
    if (rowNumber >= minRow && String(row[keyCol] ?? "").trim()) {
      last = rowNumber;
    }
  });
  return last + 1;
}

function existingValues(values, minRow, keyCol) {
  const seen = new Set();
  values.forEach((row, index) => {
    if (index + 1 >= minRow) {
      const value = String(row[keyCol] ?? "").trim();
      if (value) {
        seen.add(value);
      }
    }
  });
  return seen;
}

function findExistingRow(values, minRow, keyCol, key) {
  for (let index = minRow - 1; index < values.length; index += 1) {
    if (String(values[index][keyCol] ?? "").trim() === key) {
      return index + 1;
    }
  }
  return 0;
}

function scoreNumber(value) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function runDate(titleRows) {
  const first = titleRows[0]?.run_time ?? "";
  const match = first.match(/^\d{4}-\d{2}-\d{2}/);
  return match ? match[0] : new Date().toISOString().slice(0, 10);
}

function isoWeek(dateText) {
  const date = new Date(`${dateText}T00:00:00`);
  const target = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
  const dayNumber = target.getUTCDay() || 7;
  target.setUTCDate(target.getUTCDate() + 4 - dayNumber);
  const yearStart = new Date(Date.UTC(target.getUTCFullYear(), 0, 1));
  const weekNo = Math.ceil(((target - yearStart) / 86400000 + 1) / 7);
  return `${target.getUTCFullYear()}-W${String(weekNo).padStart(2, "0")}`;
}

function formatLocalDate(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function nextSaturday(dateText) {
  const date = new Date(`${dateText}T00:00:00`);
  const day = date.getDay();
  const diff = (6 - day + 7) % 7;
  date.setDate(date.getDate() + diff);
  return formatLocalDate(date);
}

function nextArticleId(values) {
  let max = 0;
  for (const row of values) {
    const match = String(row[0] ?? "").match(/^A(\d+)$/i);
    if (match) {
      max = Math.max(max, Number(match[1]));
    }
  }
  return `A${String(max + 1).padStart(3, "0")}`;
}

function titleNote(row) {
  const prefix = row.selected === "是" ? "AI推荐｜" : "";
  return `${prefix}${row.missing || "无"}｜${row.suggested_fix || row.strength || ""}`.slice(0, 240);
}

async function renderQa(sheetName, range, filename) {
  const preview = await workbook.render({
    sheetName,
    range,
    scale: 1,
    format: "png",
  });
  await fs.mkdir(qaDir, { recursive: true });
  await fs.writeFile(path.join(qaDir, filename), new Uint8Array(await preview.arrayBuffer()));
}

if (mode === "inspect") {
  const summary = await workbook.inspect({
    kind: "workbook,sheet,table",
    maxChars: 12000,
    tableMaxRows: 8,
    tableMaxCols: 12,
    tableMaxCellChars: 80,
  });
  console.log(summary.ndjson);
}

if (mode === "sync") {
  const titleRows = await readCsv(titleCsvPath);
  const outlineRows = await readCsv(outlineCsvPath);
  if (titleRows.length === 0) {
    throw new Error(`标题实验 CSV 为空：${titleCsvPath}`);
  }
  if (outlineRows.length === 0) {
    throw new Error(`提纲 CSV 为空：${outlineCsvPath}`);
  }

  const dateText = runDate(titleRows);
  const topic = outlineRows[0].topic || "";
  const titleSheet = workbook.worksheets.getItem("标题评分表");
  const productionSheet = workbook.worksheets.getItem("内容生产表");
  const titleValues = titleSheet.getRange("A1:L105").values;
  const productionValues = productionSheet.getRange("A1:T105").values;

  const titleSeen = existingValues(titleValues, 6, 2);
  const titleRowsToAdd = titleRows
    .filter((row) => String(row.title ?? "").trim())
    .filter((row) => !titleSeen.has(String(row.title).trim()))
    .map((row) => [
      dateText,
      topic,
      row.title,
      row.title_type,
      scoreNumber(row.audience_score),
      scoreNumber(row.item_scene_score),
      scoreNumber(row.pain_score),
      scoreNumber(row.number_score),
      scoreNumber(row.result_score),
      scoreNumber(row.title_score),
      row.decision,
      titleNote(row),
    ]);

  let titleAppendRow = findAppendRow(titleValues, 6, 2);
  if (titleRowsToAdd.length > 0) {
    const range = titleSheet.getRange(a1Range(titleAppendRow, 0, titleRowsToAdd.length, 12));
    range.values = titleRowsToAdd;
    range.format = {
      wrapText: true,
      borders: { preset: "all", style: "thin", color: "#D9E7DF" },
    };
  }

  const selectedTitle = outlineRows[0].selected_title;
  const productionSeen = existingValues(productionValues, 6, 3);
  const plannedDate = nextSaturday(dateText);
  const productionRowsToAdd = [];
  if (selectedTitle && !productionSeen.has(selectedTitle)) {
    productionRowsToAdd.push([
      nextArticleId(productionValues),
      isoWeek(dateText),
      topic,
      selectedTitle,
      "提纲生成",
      "进行中",
      "本人",
      plannedDate,
      "",
      scoreNumber(titleRows.find((row) => row.title === selectedTitle)?.title_score ?? titleRows[0].title_score),
      "",
      "",
      "",
      "",
      "",
      "",
      "",
      "",
      "待发布后填写",
      "生成正文初稿",
    ]);
  } else if (selectedTitle) {
    const existingRow = findExistingRow(productionValues, 6, 3, selectedTitle);
    if (existingRow) {
      productionSheet.getRange(`H${existingRow}`).values = [[plannedDate]];
    }
  }

  let productionAppendRow = findAppendRow(productionValues, 6, 3);
  if (productionRowsToAdd.length > 0) {
    const range = productionSheet.getRange(a1Range(productionAppendRow, 0, productionRowsToAdd.length, 20));
    range.values = productionRowsToAdd;
    range.format = {
      wrapText: true,
      borders: { preset: "all", style: "thin", color: "#D9E7DF" },
    };
  }

  const lastTitleRow = Math.max(titleAppendRow + titleRowsToAdd.length - 1, 8);
  const lastProductionRow = Math.max(productionAppendRow + productionRowsToAdd.length - 1, 9);
  const titleCheck = await workbook.inspect({
    kind: "table",
    sheetId: "标题评分表",
    range: `A5:L${Math.min(lastTitleRow, 105)}`,
    tableMaxRows: 16,
    tableMaxCols: 12,
    maxChars: 5000,
  });
  const productionCheck = await workbook.inspect({
    kind: "table",
    sheetId: "内容生产表",
    range: `A5:T${Math.min(lastProductionRow, 105)}`,
    tableMaxRows: 12,
    tableMaxCols: 20,
    maxChars: 5000,
  });
  const errors = await workbook.inspect({
    kind: "match",
    searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
    options: { useRegex: true, maxResults: 100 },
    maxChars: 3000,
  });

  await renderQa("标题评分表", `A1:L${Math.min(lastTitleRow, 18)}`, "title_score_sheet.png");
  await renderQa("内容生产表", `A1:T${Math.min(lastProductionRow, 16)}`, "content_production_sheet.png");

  const timestamp = new Date().toISOString().replace(/[-:T]/g, "").slice(0, 14);
  const parsed = path.parse(workbookPath);
  const backupPath = path.join(parsed.dir, `${parsed.name}_backup_${timestamp}${parsed.ext}`);
  await fs.copyFile(workbookPath, backupPath);

  const output = await SpreadsheetFile.exportXlsx(workbook);
  let savedPath = workbookPath;
  try {
    await output.save(workbookPath);
  } catch (error) {
    savedPath = path.join(parsed.dir, `${parsed.name}_已同步_${timestamp}${parsed.ext}`);
    await output.save(savedPath);
    console.error(`原文件可能被 WPS/Excel 占用，已另存为：${savedPath}`);
  }

  console.log(JSON.stringify({
    workbookPath,
    savedPath,
    backupPath,
    titleRowsAdded: titleRowsToAdd.length,
    productionRowsAdded: productionRowsToAdd.length,
    titleAppendRow,
    productionAppendRow,
    qaDir,
  }, null, 2));
  console.log(titleCheck.ndjson);
  console.log(productionCheck.ndjson);
  console.log(errors.ndjson);
}
