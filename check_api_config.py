from settings import ENV_PATH, load_env, safe_status


def main():
    values = load_env()
    print(f"ENV_FILE={'ok' if ENV_PATH.exists() else 'missing'}")
    for key, value in safe_status(values).items():
        print(f"{key}={value}")
    print("说明：这里只显示是否已配置，不会打印 API Key。")


if __name__ == "__main__":
    main()
