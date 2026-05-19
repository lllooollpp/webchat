import os, sys, subprocess, json, shutil
base = r"generated/2026-04-16-ai-startup-brand-ai-company"
os.makedirs(base, exist_ok=True)
tasks = [
    ("img1", "科技创业插画，增长曲线看板与团队协作，蓝青配色，清晰信息图构图，极简插画风格", rf"{base}/img1.jpg"),
    ("img2", "创业者白板讨论产品定位与客户价值，办公室场景，柔和侧光，蓝橙平衡配色，手绘信息图风格", rf"{base}/img2.jpg"),
    ("img3", "GEO时代内容资产迁移路径图，从SEO到AI引用，流程箭头与图标，冷色调，Flat UI", rf"{base}/img3.jpg"),
    ("img4", "品牌原生智能体四层架构图，资产接入约束编排生成执行审计回放，模块化信息图，蓝色科技感，Flat UI", rf"{base}/img4.jpg"),
    ("img5", "AI产品路线图看板，MVP到规模化三阶段里程碑，时间轴与任务卡片，简洁现代，极简插画风格", rf"{base}/img5.jpg"),
    ("img6", "AI商业模式结构图，订阅制加增值模块加结果分成，图表化表达，蓝绿色主色，手绘信息图风格", rf"{base}/img6.jpg"),
    ("img7", "AI原生创业团队组织分工图，产品模型方案客户成功协同，扁平角色插画，专业简洁，Flat UI", rf"{base}/img7.jpg"),
    ("img8", "创业团队夜间复盘路线图，长期壁垒与复购飞轮，城市夜景窗外，温暖灯光，现代扁平插画风", rf"{base}/img8.jpg"),
]
res = []
for name, prompt, out in tasks:
    cmd = [sys.executable, "scripts/qwen_image_generator.py", "--prompt", prompt, "--output", out]
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='ignore', timeout=240)
        exists = os.path.exists(out)
        is_file = os.path.isfile(out)
        status = "success" if cp.returncode == 0 else "failed"
        reason = ""
        if cp.returncode != 0:
            txt = (cp.stderr or "") + "\n" + (cp.stdout or "")
            lines = [x.strip() for x in txt.splitlines() if x.strip()]
            reason = lines[-1] if lines else f"exit_code={cp.returncode}"
        if not is_file and os.path.isdir(out):
            files = [f for f in os.listdir(out) if os.path.isfile(os.path.join(out,f))]
            reason = (reason + "; " if reason else "") + f"output_is_directory({len(files)} files)"
        res.append({"image": name, "status": status, "file_exists": exists, "is_file": is_file, "reason": reason})
    except subprocess.TimeoutExpired:
        exists = os.path.exists(out)
        is_file = os.path.isfile(out)
        res.append({"image": name, "status": "failed", "file_exists": exists, "is_file": is_file, "reason": "timeout(240s)"})

# execute final copy intent
img1 = rf"{base}/img1.jpg"
cover = rf"{base}/cover.jpg"
copy_status = "success"
copy_reason = ""
try:
    # mimic PowerShell Copy-Item behavior with file copy expectation
    shutil.copy2(img1, cover)
except Exception as e:
    copy_status = "failed"
    copy_reason = str(e)
res.append({"image":"cover", "status":copy_status, "file_exists":os.path.exists(cover), "is_file":os.path.isfile(cover), "reason":copy_reason})
print(json.dumps(res, ensure_ascii=False))
