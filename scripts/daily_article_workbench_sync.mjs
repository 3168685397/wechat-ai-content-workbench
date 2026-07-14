import fs from "node:fs/promises";
import path from "node:path";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

function getArg(name, fallback = "") {
  const index = process.argv.indexOf(name);
  if (index === -1 || index + 1 >= process.argv.length) return fallback;
  return process.argv[index + 1];
}

function findRow(values, articleId) {
  for (let index = 0; index < values.length; index += 1) {
    if (String(values[index][0] ?? "").trim() === articleId) return index + 1;
  }
  return 0;
}

function clearSheet(sheet, range = "A1:K160") {
  sheet.getRange(range).clear({ applyTo: "all" });
}

const workbookPath = getArg("--workbook", "公众号AI内容工作台.xlsx");
const resultPath = getArg("--result", "data\\latest_daily_article.json");
const qaDir = getArg("--qa-dir", "reports\\daily_article_workbench_qa");

const result = JSON.parse(await fs.readFile(resultPath, "utf8"));
const input = await FileBlob.load(workbookPath);
const workbook = await SpreadsheetFile.importXlsx(input);

let articleRow = 0;
try {
  const productionSheet = workbook.worksheets.getItem("内容生产表");
  const productionValues = productionSheet.getRange("A1:T180").values;
  articleRow = findRow(productionValues, result.article_id);
  if (articleRow) {
    productionSheet.getRange(`C${articleRow}`).values = [[result.topic || "每日自动创作"]];
    productionSheet.getRange(`D${articleRow}`).values = [[result.title || ""]];
    productionSheet.getRange(`E${articleRow}`).values = [[result.stage || "每日自动创作：正文初稿"]];
    productionSheet.getRange(`F${articleRow}`).values = [["待人工质检配图"]];
    productionSheet.getRange(`T${articleRow}`).values = [["人工质检标题、摘要、封面、正文和教学型配图；检查每张图是否讲清一个穿搭动作，通过后再进入定稿排版"]];
  }
} catch {
  articleRow = 0;
}

const sheet = workbook.worksheets.getOrAdd("每日创作记录");
clearSheet(sheet);
sheet.showGridLines = false;

sheet.getRange("A1:H1").merge();
sheet.getRange("A1").values = [["每日自动创作记录"]];
sheet.getRange("A2:H10").values = [
  ["日期", result.date || "", "文章ID", result.article_id || "", "状态", result.status || "", "", ""],
  ["标题", result.title || "", "阶段", result.stage || "正文初稿", "生成方式", result.used_model || "", "", ""],
  ["草稿目录", result.draft_dir || "", "内容生产表行", articleRow || "未定位", "", "", "", ""],
  ["正文初稿", result.files?.article || "", "精修稿", result.files?.article_refined || "", "", "", "", ""],
  ["微信HTML", result.files?.article_refined_html || "", "排版预览", result.files?.article_layout_preview || "", "", "", "", ""],
  ["质检清单", result.files?.quality_checklist || "", "封面建议", result.files?.cover_suggestions || "", "", "", "", ""],
  ["教学配图方案", result.files?.visual_teaching_plan || "", "目标图片数", result.visual_image_count_target || "", "配图状态", result.visual_pack_status || "", "", ""],
  ["元数据", result.files?.article_yaml || "", "摘要", result.files?.summary || "", "", "", "", ""],
  ["主线边界", "自动创作到正文初稿；不自动发布、不自动群发。", "", "", "", "", "", ""],
];

sheet.getRange("A1:H1").format = {
  fill: "#143D33",
  font: { bold: true, color: "#FFFFFF", size: 16 },
};
sheet.getRange("A2:H10").format = {
  fill: "#E6F4EA",
  wrapText: true,
  borders: { preset: "all", style: "thin", color: "#D9E7DF" },
};
sheet.getRange("A:A").format.columnWidth = 16;
sheet.getRange("B:B").format.columnWidth = 72;
sheet.getRange("C:H").format.columnWidth = 18;

const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 100 },
  maxChars: 3000,
});

await fs.mkdir(qaDir, { recursive: true });
for (const [sheetName, filename] of [
  ["内容生产表", "content_production_daily_article.png"],
  ["每日创作记录", "daily_article_record_sheet.png"],
]) {
  const preview = await workbook.render({
    sheetName,
    autoCrop: "all",
    scale: 1,
    format: "png",
  });
  await fs.writeFile(path.join(qaDir, filename), new Uint8Array(await preview.arrayBuffer()));
}

const timestamp = new Date().toISOString().replace(/[-:T]/g, "").slice(0, 14);
const parsed = path.parse(workbookPath);
const backupPath = path.join(parsed.dir, `${parsed.name}_backup_每日创作_${timestamp}${parsed.ext}`);
await fs.copyFile(workbookPath, backupPath);

const output = await SpreadsheetFile.exportXlsx(workbook);
let savedPath = workbookPath;
try {
  await output.save(workbookPath);
} catch {
  savedPath = path.join(parsed.dir, `${parsed.name}_每日创作_${timestamp}${parsed.ext}`);
  await output.save(savedPath);
}

console.log(JSON.stringify({
  savedPath,
  backupPath,
  articleRow,
  sheet: "每日创作记录",
  updatedFields: {
    当前阶段: result.stage || "每日自动创作：正文初稿",
    状态: "待人工质检配图",
    下一步动作: "人工质检标题、摘要、封面、正文和教学型配图；通过后再进入定稿排版",
  },
  qaDir: path.resolve(qaDir),
  formulaErrors: errors.ndjson ? errors.ndjson.trim() : "",
}, null, 2));
