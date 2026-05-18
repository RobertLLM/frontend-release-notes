# Frontend Release Notes Skill

`git-frontend-release-notes` 是一个 Codex skill，用于根据前端项目的 Git 仓库自动生成最新版本发布说明。

它会识别仓库中的最新版本号，获取当前版本范围内的提交说明列表，并将这些提交说明整理成面向用户或团队的版本发布说明。

## 功能

- 从 Git URL 或本地 Git 仓库生成发布说明
- 自动识别最新语义化版本 tag，例如 `v1.2.3`、`frontend-v1.2.3`、`web@1.2.3`
- 在没有 tag 时读取前端项目 `package.json` 中的 `version`
- 获取当前版本范围内的提交说明列表
- 根据提交类型自动归类：
  - 功能更新
  - 问题修复
  - 性能优化
  - 重构调整
  - 文档更新
  - 测试调整
  - 构建与 CI
  - 工程维护
  - 破坏性变更
- 根据提交说明总结出中文或英文版本说明
- 保留原始提交列表作为发布说明依据
- 支持 Markdown 和 JSON 输出

## 目录结构

```text
git-frontend-release-notes/
├── SKILL.md
├── agents/
│   └── openai.yaml
└── scripts/
    └── generate_release_notes.py
```

## 在 Codex 中使用

在 Codex 中直接引用 skill：

```text
使用 $git-frontend-release-notes，帮我根据这个仓库生成最新版本说明：https://github.com/example/frontend-app.git
```

指定分支：

```text
使用 $git-frontend-release-notes，帮我根据 main 分支生成最新版本说明：https://github.com/example/frontend-app.git
```

指定前端项目目录：

```text
使用 $git-frontend-release-notes，前端项目在 apps/web，根据这个仓库生成最新版本说明：https://github.com/example/monorepo.git
```

## 命令行使用

直接运行脚本：

```bash
python3 git-frontend-release-notes/scripts/generate_release_notes.py <git-url-or-local-path>
```

示例：

```bash
python3 git-frontend-release-notes/scripts/generate_release_notes.py https://github.com/example/frontend-app.git
```

## 常用参数

指定分支：

```bash
python3 git-frontend-release-notes/scripts/generate_release_notes.py <repo> --branch main
```

指定版本：

```bash
python3 git-frontend-release-notes/scripts/generate_release_notes.py <repo> --version v1.2.3
```

指定版本范围：

```bash
python3 git-frontend-release-notes/scripts/generate_release_notes.py <repo> --from v1.2.2 --to v1.2.3
```

指定前端项目路径：

```bash
python3 git-frontend-release-notes/scripts/generate_release_notes.py <repo> --frontend-path apps/web
```

只输出总结后的版本说明：

```bash
python3 git-frontend-release-notes/scripts/generate_release_notes.py <repo> --summary-only
```

输出英文版本说明：

```bash
python3 git-frontend-release-notes/scripts/generate_release_notes.py <repo> --language en
```

输出 JSON：

```bash
python3 git-frontend-release-notes/scripts/generate_release_notes.py <repo> --format json
```

## 输出内容

默认输出 Markdown，包含：

- 版本信息
- 版本说明
- 更新明细
- 提交说明列表
- 注意事项

示例结构：

```markdown
# 版本 1.2.3

## 版本信息

- 发布日期: 2026-05-18
- 仓库: `https://github.com/example/frontend-app.git`
- 版本来源: git tag (high confidence)
- 提交范围: `v1.2.2..v1.2.3`

## 版本说明

- 本次版本包含 12 条提交说明，主要覆盖功能更新、问题修复和工程维护。
- 整体来看，本次发布新增了用户可感知的功能能力，并修复了已知问题。

## 更新明细

### 功能更新

- add user settings page

### 问题修复

- fix login redirect issue

## 提交说明列表

- `abc1234` 2026-05-18 feat: add user settings page
- `def5678` 2026-05-18 fix: fix login redirect issue
```

## 版本识别规则

优先使用最新语义化 Git tag：

- `v1.2.3`
- `frontend-v1.2.3`
- `web@1.2.3`

如果没有可用 tag，则按以下顺序查找 `package.json`：

1. `--frontend-path` 指定目录
2. 仓库根目录
3. `apps/web/package.json`
4. `packages/web/package.json`
5. `frontend/package.json`
6. `web/package.json`

如果 tag 和 `package.json` 版本都无法识别，则使用 `HEAD` 作为草稿版本。

## 注意事项

- 发布说明基于提交说明生成，不会凭空创造未出现在提交中的产品变化。
- 提交信息越规范，生成的版本说明越准确。
- 推荐使用 Conventional Commits，例如 `feat:`、`fix:`、`docs:`、`refactor:`。
