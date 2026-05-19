import os
import requests
import json
import argparse
from urllib.parse import urlparse
from dotenv import load_dotenv

# 加载 .env
load_dotenv()

def generate_image(prompt, output_dir="."):
    """调用通义千问 API 生成图片并保存到本地"""
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise ValueError("请在 .env 文件中设置 DASHSCOPE_API_KEY")
        
    url = "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    
    data = {
        "model": "qwen-image-2.0-pro-2026-03-03",
        "input": {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "text": prompt
                        }
                    ]
                }
            ]
        },
        "parameters": {
            "negative_prompt": "低分辨率，低画质，肢体畸形，手指畸形，画面过饱和，蜡像感，人脸无细节，过度光滑，画面具有AI感。构图混乱。文字模糊，扭曲。",
            "prompt_extend": True,
            "watermark": False,
            "size": "2048*2048"
        }
    }
    
    print("正在调用通义千问 qwen-image-2.0-pro 生图 API...")
    response = requests.post(url, headers=headers, json=data)
    
    if response.status_code != 200:
        print(f"API 调用失败: {response.text}")
        response.raise_for_status()
    
    result = response.json()
    image_url = result["output"]["choices"][0]["message"]["content"][0]["image"]
    print(f"API 调用成功，获取到图片 URL: {image_url[:60]}...")
    
    # 解析文件名并下载图片
    parsed_url = urlparse(image_url)
    filename = os.path.basename(parsed_url.path)
    if not filename:
        filename = "generated_image.png"
    
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, filename)
    print(f"正在下载图片到: {output_path}")
    
    img_resp = requests.get(image_url)
    img_resp.raise_for_status()
    
    with open(output_path, "wb") as f:
        f.write(img_resp.content)
        
    return output_path

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="调用通义千问 API 生成图片")
    parser.add_argument("--prompt", type=str, help="生图的提示词", required=True)
    parser.add_argument("--output", type=str, default=".", help="图片保存目录")
    
    args = parser.parse_args()
    
    try:
        saved_path = generate_image(args.prompt, args.output)
        print(f"图片生成完成: {saved_path}")
    except Exception as e:
        print(f"执行失败: {e}")
