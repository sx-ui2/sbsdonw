import os
import requests
import time
import re

# 读取输入
raw_url = os.environ.get("RAW_URL")

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/123.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.sbs.co.kr/",
}

if not raw_url:
    print("❌ 错误：没有提供 RAW_URL")
    exit(1)

print(f"原始链接: {raw_url}")

# ================= 1. 提取核心时间戳 =================
match = re.search(r'(\d{4}-\d{2}-\d{2}-)(\d{9})', raw_url)
if not match:
    print("❌ 错误：无法从链接中提取 9 位时间戳 (例如 013117572)")
    exit(1)

prefix = match.group(1)      # 例如 "2024-01-31-"
time_str = match.group(2)    # 例如 "013117572"
print(f"提取到日期前缀: {prefix}")
print(f"提取到 9 位时间戳: {time_str}")

# ================= 2. 遍历参数 =================
start_num = int(time_str)   # 从原时间戳本身开始
MIN_NUM = 0                 # 遍历下界（含）
MAX_ATTEMPTS = 300          # 最大尝试次数，防止无限循环
SLEEP_BETWEEN = 0.8         # 每次请求间隔，避免被限流

print(f"遍历起点: {start_num:09d}，下界: {MIN_NUM:09d}")

# ================= 3. 向前（递减）遍历 =================
success = False
attempt = 0

for num in range(start_num, MIN_NUM - 1, -1):
    attempt += 1
    if attempt > MAX_ATTEMPTS:
        print(f"⚠️ 已达到最大尝试次数 {MAX_ATTEMPTS}，停止遍历")
        break

    new_time_str = f"{num:09d}"   # 补零到 9 位
    new_url = raw_url.replace(time_str, new_time_str, 1)

    print(f"\n[{attempt}] 尝试时间戳: {new_time_str}  ->  {new_url}")

    try:
        resp = requests.get(new_url, headers=headers, timeout=30, stream=True)
    except requests.RequestException as e:
        print(f"    ❌ 请求异常: {e}")
        time.sleep(SLEEP_BETWEEN)
        continue

    status = resp.status_code
    ctype = resp.headers.get("Content-Type", "")
    clen = resp.headers.get("Content-Length", "?")
    print(f"    HTTP {status} | Content-Type: {ctype} | Length: {clen}")

    if status == 200:
        # 防止把 HTML 错误页当成视频保存
        if ctype and ("html" in ctype.lower() or "json" in ctype.lower()):
            print("    ⚠️ 返回网页/JSON，判定无效，继续向前遍历")
            resp.close()
            time.sleep(SLEEP_BETWEEN)
            continue

        out_name = f"output_{new_time_str}.mp4"
        try:
            with open(out_name, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            print(f"    ✅ 成功并保存到 {out_name}")
            success = True
            resp.close()
            break
        except Exception as e:
            print(f"    ❌ 保存失败: {e}")
            resp.close()
            time.sleep(SLEEP_BETWEEN)
            continue
    else:
        resp.close()
        time.sleep(SLEEP_BETWEEN)

if not success:
    print("\n❌ 遍历结束，未找到可用链接")
else:
    print("\n🎉 完成")
