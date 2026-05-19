import os
import shutil

dir_path = 'generated/2026-04-13-skill-is-dead-mcp-future'
for item in os.listdir(dir_path):
    full_path = os.path.join(dir_path, item)
    if os.path.isdir(full_path) and item.startswith('img'):
        files = os.listdir(full_path)
        for f in files:
            if f.endswith('.png'):
                target_name = item + ('.png' if not item.endswith('.png') else '')
                tmp_dir = full_path + '_dir'
                os.rename(full_path, tmp_dir)
                shutil.move(os.path.join(tmp_dir, f), os.path.join(dir_path, target_name))
                break
        shutil.rmtree(tmp_dir)
print("Flatten done.")
