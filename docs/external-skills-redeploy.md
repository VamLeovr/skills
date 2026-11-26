# External Skills Redeploy Guide (Scheme B)

为保持本 Private 仓库轻量（核心源码与自建技能约 3 MB）并避免嵌套 `.git` 损坏或提交大型媒体/虚拟环境，本仓库 `.gitignore` 采用 **方案 B** 处理外部技能。换新电脑部署时按本清单执行拉取与软链即可完整复原。

---

## 一、整目录忽略、需重新拉取部署的 6 个外部技能

以下 6 个技能目录在当前 Mac 原地保留且软链完好，未提交至本仓库；换机后请克隆至 `~/Developer/codex-skills/skills/<name>`（或冷仓库 `~/.skills-manager/skills/<name>`），再补齐冷/热/Codex 软链：

| 技能目录 | 本机体积 | 上游 GitHub 仓库 | 锁定参考版本 | 换机部署要点 |
| :--- | ---: | :--- | :--- | :--- |
| `skills/cn-resume-optimizer` | 204 KB | `https://github.com/WufeiHalf/cn-resume-optimizer.git` | `95922cc` | 独立嵌套 Git 仓库，直接 `git clone` 后软链至冷仓库/热列表 |
| `skills/interview-system` | 1.9 MB | `https://github.com/wangweicugw/interview-system.git` | `088a85b` | 独立嵌套 Git 仓库，直接 `git clone` 后软链至冷仓库/热列表 |
| `skills/resume-optimizer` | 168 KB | `https://github.com/wyh0626/resume-optimizer.git` | `a1eefef` | 独立嵌套 Git 仓库，直接 `git clone` 后软链至冷仓库/热列表 |
| `skills/academic_niceslides` | 674 MB（含 648 MB `.venv`） | `https://github.com/mamingatzu/academic_niceslides.git` | upstream main | 克隆后按其 `requirements.txt` 重建 `.venv`（`.venv/` 不入库） |
| `skills/last30days` | 17 MB | `https://github.com/mvanhorn/last30days-skill` | upstream main | 拉取仓库后部署并按需配置其依赖环境 |
| `skills/darwin-skill` | 5.1 MB | `https://github.com/alchaincyf/darwin-skill`（MIT） | `5a8e633` | 拉取仓库后软链至冷仓库/热列表 |

### 一键拉取示例（换机时执行）

```bash
cd ~/Developer/codex-skills/skills

git clone https://github.com/WufeiHalf/cn-resume-optimizer.git cn-resume-optimizer
git clone https://github.com/wangweicugw/interview-system.git interview-system
git clone https://github.com/wyh0626/resume-optimizer.git resume-optimizer
git clone https://github.com/mamingatzu/academic_niceslides.git academic_niceslides
git clone https://github.com/mvanhorn/last30days-skill.git last30days
git clone https://github.com/alchaincyf/darwin-skill.git darwin-skill

# 重建冷仓库、Antigravity 热列表与 Codex 软链
cd ~/Developer/codex-skills
scripts/link-antigravity-skills.sh --hot cn-resume-optimizer interview-system resume-optimizer academic_niceslides last30days darwin-skill
scripts/link-runtime-skills.sh cn-resume-optimizer interview-system resume-optimizer academic_niceslides last30days darwin-skill
```

---

## 二、核心源码已随本仓库备份、仅排除大图的 2 个技能

以下 2 个技能未检索到公开 GitHub 上游地址；为防换机丢失核心代码同时避免仓库膨胀，本仓库已纳入其全部 `SKILL.md`、参考文档与脚本，仅用 `.gitignore` 排除大体积静态图片/示例目录：

| 技能目录 | 已入库核心源码 | 已通过 `.gitignore` 排除（留本地） |
| :--- | :--- | :--- |
| `skills/rw-consulting-ppt` | 核心 `SKILL.md` 与模板/规则（约 140 KB） | `examples/`（约 36.2 MB）、`assets/`（约 3.3 MB，含联系二维码） |
| `skills/lieflat-less-ai-tone` | 核心 `SKILL.md`、脚本与参考规则（约 219 KB） | `assets/`（约 3.07 MB 宣传头图） |

> 若换机后需要上述 2 个技能的静态示例图片，可从原 Mac 本地对应目录直接拷贝，技能核心运行逻辑已随本仓库完整恢复。

---

## 三、本地保留但未入库的历史辅助目录

- `ask-matt-skill-map/`（20.85 MB，2026-07 Windows WorkBuddy 导出压缩包与副本）
- `.learnings/`（2.2 KB，本地零散报错记录）
- `skills/power-bill-router/.venv/`（本机 Python 虚拟环境，换机按项目依赖重建）
