import subprocess
import os
from pathlib import Path
from datetime import datetime

def run_git_sync():
    """Automatic Git Add-Commit-Push workflow. Returns (success: bool, msg: str)."""
    repo_dir = Path(__file__).parent.parent
    os.chdir(repo_dir)
    
    print(">>> [Git Sync] Starting automatic backup...")

    # 1. Check if git is initialized
    if not (repo_dir / ".git").exists():
        err = "本地尚未初始化 Git 仓库。请先在终端运行 'git init'。"
        print(f"❌ {err}")
        return False, err

    try:
        # 2. Add
        subprocess.run(["git", "add", "."], check=True)
        
        # 3. Commit
        # Check if there are changes
        status = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True).stdout
        if not status:
            msg = "✨ 代码已是最新，无需同步。"
            print(msg)
            return True, msg

        commit_msg = f"Auto backup: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        subprocess.run(["git", "commit", "-m", commit_msg], check=True)
        
        # 4. Push
        print(">>> Pushing to GitHub (origin/main)...")
        # 显式推送到 origin main
        res = subprocess.run(["git", "push", "origin", "main"], capture_output=True, text=True)
        
        if res.returncode == 0:
            msg = "✅ 成功：项目已备份至 GitHub！"
            print(msg)
            return True, msg
        else:
            err = res.stderr
            if "remote" in err and ("not found" in err or "resolve host" in err):
                msg = "❌ 推送失败：未检测到远程仓库 (Remote)。请按照教程绑定 GitHub 地址。"
            elif "Permission denied" in err or "403" in err:
                msg = "❌ 推送失败：权限拒绝。请检查您的 SSH Key 或 Token 配置。"
            else:
                msg = f"❌ 推送失败：{err[:100]}..."
            print(f"  [ERROR] {err}")
            return False, msg
            
    except subprocess.CalledProcessError as ce:
        return False, f"Git 命令执行出错: {ce}"
    except Exception as e:
        return False, f"意外错误: {e}"

if __name__ == "__main__":
    success, message = run_git_sync()
    if not success:
        exit(1)
