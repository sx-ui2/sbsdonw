import os
import requests
import time
import re
import sys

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
# 兼容你提供的格式 2019-01-01-013117572
match = re.search(r'(\d{4}-\d{2}-\d{2}-)(\d{9})', raw_url)
if not match:
    print("❌ 错误：无法从链接中提取 9 位时间戳 (例如 013117572)")
    exit(1)

prefix = match.group(1)      # 例如 "2019-01-01-"
time_str = match.group(2)    # 例如 "013117572"
print(f"提取到日期前缀: {prefix}")
print(f"提取到 9 位时间戳: {time_str}")

# ================= 2. 遍历参数 =================
start_num = int(time_str)   # 从原时间戳本身开始
MIN_NUM = 0                 # 遍历下界（含）
MAX_ATTEMPTS = 100000       # 最大尝试次数（提高上限）
SLEEP_BETWEEN = 0.3         # 每次请求间隔（0.3秒，太短容易封IP，太长跑得慢）

print(f"遍历起点: {start_num:09d}，下界: {MIN_NUM:09d}，最大尝试: {MAX_ATTEMPTS}")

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

    # 每 50 次打印一次进度，避免日志刷屏
    if attempt == 1 or attempt % 50 == 0:
        print(f"--- 进度: 已尝试 {attempt} 次，当前时间戳: {new_time_str} ---")

    try:
        resp = requests.get(new_url, headers=headers, timeout=15, stream=True)
    except requests.RequestException as e:
        # 网络波动直接跳过，不刷屏
        time.sleep(SLEEP_BETWEEN)
        continue

    status = resp.status_code
    ctype = resp.headers.get("Content-Type", "")
    
    # 只有状态码不是 404/403 或者有内容长度时才打印详细日志
    if status not in (404, 403):
        clen = resp.headers.get("Content-Length", "?")
        print(f"[{attempt}] 测试: {new_time_str} | HTTP {status} | Type: {ctype} | Len: {clen}")

    if status == 200:
        # 如果是 m3u8 播放列表，内容通常是 text/plain 或 application/vnd.apple.mpegurl
        # 这里判断如果不是明显的报错网页，就认为可能是有效流
        if ctype and ("html" in ctype.lower() or "json" in ctype.lower()):
            resp.close()
            time.sleep(SLEEP_BETWEEN)
            continue

        # 由于你提供的是 m3u8 链接，保存为 .m3u8 更合理
        out_name = f"output_{new_time_str}.m3u8"
        try:
            with open(out_name, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            print(f"\n✅ 成功找到有效链接并保存到 {out_name}")
            print(f"🔗 有效的 URL: {new_url}")
            
            # 尝试打印文件前几行（如果是 m3u8，会有 #EXTM3U 标识）
            with open(out_name, "r", encoding="utf-8", errors="ignore") as f:
                first_lines = [next(f).strip() for _ in range(3) if f]
                print(f"文件头部内容: {first_lines}")
                
            success = True
            resp.close()
            break
        except Exception as e:
            print(f"❌ 保存失败: {e}")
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
