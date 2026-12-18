# 财经剪辑 Skill & 风格库套件（Finance Editing Kit）

> 适用于 2–5 分钟、9:16 竖屏（1080×1920）财经、商业、行业与政策解读口播视频的全流程 AI 辅助剪辑工作区。  
> 内置 **财经剪辑 Skill**、**工作区执行铁律 (`AGENTS.md`)**、**小Lin说 / 温义飞风格库（含离线商用字体、参考帧、原片动效切片与可参数化 HTML 动效模块）** 以及 **自家成品组件库**。

> **注意**：本仓库包含内部制片方法论与原片参考素材（仅作视觉标杆，严禁直接剪入成片），**请务必保持为 GitHub 私有仓库（Private）**，不要公开发布。

---

## 一、目录结构

```text
finance-editing-kit/
├── .agents/
│   └── skills/
│       └── 财经剪辑/                   # AI Agent 技能主体与质检清单
│           ├── SKILL.md
│           └── references/
│               └── visual-and-qa-checklist.md
├── AGENTS.md                           # 工作区常驻铁律（全画幅、安全区、字幕字体等）
├── 小lin说风格规范.md                  # 视觉叙事、皮肤与组件设计参考
├── 风格库/                             # 多风格视觉库（字体、参考帧、动效切片、可参数化模块、本地工作台）
├── 财经剪辑组件库/                     # 已审定可复用的成品组件
├── 打开剪辑风格库.command              # macOS 双击打开风格库工作台
└── 打开剪辑风格库.bat                  # Windows 双击打开风格库工作台
```

---

## 二、同事安装与使用指南

### 1. 克隆仓库

```bash
git clone <你的私有 GitHub 仓库地址>
cd finance-editing-kit
```

### 2. 环境准备（一次性）

1. **安装正文字幕字体（必装）**：  
   打开 `风格库/小lin说/字体/`，双击安装其中的字体文件（尤其是 `XinYiGuanHei-Regular.ttf` 字体圈欣意冠黑体 Regular，以及其余离线商用字体）。
2. **基础命令行工具**：
   - `Python 3`（用于运行风格库工作台与 `render_module.py` 参数化生成镜头）
   - `FFmpeg`（用于抽帧、音视频核查与合成）
3. **剪辑软件 / MCP（按需）**：如需直接联动 ChatCut Desktop 或剪映专业版，请提前在本地安装对应软件及 MCP 插件。

### 3. 在 AI 工具中启用 Skill

#### 方式 A：工作区直接打开（推荐，零配置）
- **Antigravity / Cursor / Claude Code / Codex**：直接将克隆下来的 `finance-editing-kit` 文件夹作为工作区打开。
- 系统会自动识别 `.agents/skills/财经剪辑/SKILL.md` 与根目录的 `AGENTS.md`。
- 新建每一期项目时，建议在 `projects/<本期项目名>/` 下放粗剪视频与 SRT（已在 `.gitignore` 中忽略，不会污染仓库），然后直接对 AI 说：
  > 「帮我按财经剪辑流程处理 `projects/xxx/` 里的粗剪和字幕，先出文字分镜表」

#### 方式 B：全局安装 Skill（希望在任意目录都能触发）
如果你需要在电脑任意文件夹里唤起该 Skill，可将 `.agents/skills/财经剪辑` 复制到本机全局 skills 目录：

- **macOS / Linux**：
  ```bash
  mkdir -p ~/.agents/skills
  cp -R .agents/skills/财经剪辑 ~/.agents/skills/
  ```
- **Windows (PowerShell)**：
  ```powershell
  New-Item -ItemType Directory -Force "$env:USERPROFILE\.agents\skills"
  Copy-Item -Recurse -Force ".\.agents\skills\财经剪辑" "$env:USERPROFILE\.agents\skills\"
  ```

> **提示**：即便全局安装了 Skill，实际做项目时仍建议在 `finance-editing-kit` 目录（或其子目录）下开展，这样 Agent 才能自动加载 `AGENTS.md` 与 `风格库/`。

---

## 三、打开本地「剪辑风格库工作台」

在浏览器里查看参考帧、0.5x 慢放原片动效切片、预览可参数化动效模块，或上传沉淀新素材：

- **macOS**：直接双击根目录的 `打开剪辑风格库.command`（如首次提示无权限，终端运行一次 `chmod +x 打开剪辑风格库.command`）。
- **Windows**：直接双击根目录的 `打开剪辑风格库.bat`。
- 启动后浏览器自动访问：`http://127.0.0.1:8791/%E9%A3%8E%E6%A0%BC%E5%BA%93/index.html`

---

## 四、团队日常更新同步

当团队更新了分镜流程、规范或沉淀了新的动效模块后：

```bash
git pull
```

如果本地只修改了 `projects/` 下的单集素材，由于已被 `.gitignore` 忽略，不会产生冲突。
