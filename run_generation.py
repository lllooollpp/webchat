import os
import subprocess

prompts = [
    "医疗软件行业洗牌重构概念图，展现传统断裂与云端未来互联，数据流动，科技蓝灰配色，极简插画风",
    "医疗改革核心数据信息图，包括70、107、200项互认、52.6%等节点，现代扁平数据面板风格",
    "医院数据互联互通打破信息孤岛架构图，孤立系统打破边界，连接到发光的中心区域平台，深色科技风",
    "基层云HIS与县域医共体互联数据大屏，展现大量村级和县级节点的数据同步箭头，现代UI风格",
    "医院精细化运营与各类成本结算辅助决策分析面板图，立体全息投射多维图表，商务蓝配色"
]

output_dir = "generated/2026-04-12-guangzhou-health-conference"

for p in prompts:
    print(f"Generating image for: {p}")
    subprocess.run(["python", "scripts/qwen_image_generator.py", "--prompt", p, "--output", output_dir])

print("Processing images in markdown...")
subprocess.run(["python", "scripts/image_handler.py", "process", f"{output_dir}/article.md", "-o", f"{output_dir}/article_processed.md"])

print("Converting to HTML...")
subprocess.run(["python", "scripts/html_converter.py", f"{output_dir}/article_processed.md", "-o", f"{output_dir}/article.html"])

print("All done.")
