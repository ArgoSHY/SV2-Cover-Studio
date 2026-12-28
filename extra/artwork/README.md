# Artwork Extra · 可选封面

仅在用户要求封面时启用 [sv2-artwork](../../.agents/skills/sv2-artwork/SKILL.md)。从仓库根目录运行，替换为实际批次、原曲、公开曲名和角色。可省略 `--audio`，多位角色重复传 `--character`。

```sh
python extra/artwork/prepare.py work/0001_demo/v001 --audio work/0001_demo/00_original/song.mp3 --title "Song" --artist "Artist" --character "Singer" --mood "quiet moonlight"
```

脚本离线创建 `08_artwork/session-*/`，其中 `references/` 存放本次提取的内嵌封面，`drafts/` 存放成图，`brief.json` 记录参考和提示词。没有内嵌封面时 `embedded` 为 false。Python 不生成图片。

## 本地人物素材

本地素材库按组放在 `extra/references/<组名>/`，供封面、歌词视频等工具共用，不提交 Git。旧版用户将本地的 `extra/artwork/references/` 移到 `extra/references/`，保留组名及子目录。歌曲批次内的 `references/` 留在原处。

用户要求生成或修改涉及 HHW 乐队人物的封面时，Agent 可主动在上述命令追加 `--reference-set HALO`，不用用户再指定素材路径。其他任务省略此参数，脚本不访问素材库。

- 只在 `extra/references/HALO/` 及其子目录查找 PNG、JPEG、WebP。输出 `local_candidates` 为仓库相对路径。素材组名不代表图中人物身份。
- 按本次角色和造型挑选少量候选，打开原图核实。将选定图的路径填入 `brief.json` 中对应 `character` 的 `file`，标记 `source` 为 `local`，将实际特征写入 `verified_features`。使用原图作为人物参考，不复制素材库，不把候选清单写入交接。
- 缺失、不匹配或用户指定官方版本时核对官方来源。本地图片不自动视为官方立绘。遵守使用许可，不将私人文件、路径或提示词发往外部，不提交 Git。

按实际展示顺序记录 `display_order`，保留提示词、各版独立文件名和 `preferred`。用户选定后可用[交接](../../docs/agents/HANDOFF.md)的 `--artwork` 登记批次内成图。未经要求不发布或改写音频标签。

## English

The offline helper prepares a private artwork session. Only for a requested HHW cover creation or edit, add `--reference-set HALO` to list local candidates. Inspect just the relevant images and bind verified references to the corresponding characters. Originals stay local.
