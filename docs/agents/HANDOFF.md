# 私人进度与跨设备迁移

选唱后记录选定工程与零点干声。精调后若做了局部重唱，在 `--verified` 写明补救前后版本、前句至后句的连续实听区间、干声与混音的衔接和整体唱感、采用或回退理由。未听完的部分写入 `--pending`，用 `--next` 指明复听范围，保留补救前的偏好版本。

在仓库根目录运行，参数中的文件路径相对 job。每次生成一份新的 `handoff-时间戳.json`，只用 Python 标准库。输出最后一行给出文件路径。

```sh
python scripts/handoff.py work/demo/v001
python scripts/handoff.py work/demo/v001 --project 04_sv2/native.svp --verified "已核对主唱起点" --pending "尾声待听" --next "导出独唱"
```

第二条要求工程已存在。可选 `--preferred` 指向偏好试听稿，`--approved` 只用于明确验收的文件。未指定的字段继承上一份，传入单独的 `-` 清空。换工程时复查旧结论，不要把旧版验收套给新版。文件清单由工具扫描，听感和下一步需要代理据实填写。

换电脑时克隆代码，私下复制完整歌曲目录，包括输入、各版本、配置与交接记录。不要上传到公共仓库。选择目标 job 中按文件名排序最后一份记录，检查 decisions、文件存在性和当前用户指示。绝对路径以新机器实况为准。重新链接 SV2 工程素材，不要复用旧的渲染目录。记录中的 stage 只反映 CLI 阶段。

若只有 Git 克隆，可恢复制作方法，无法恢复私人歌曲。交接记录禁止记录令牌或密码。

## 完结与本地发布副本

确认完结后，将验收的各格式用相同主文件名放入同一个 07_final 子目录。运行下例，按实际文件替换参数。无封面可省略 --artwork，清空旧选择用 --artwork -。

```sh
python scripts/handoff.py work/demo/v001 --approved 07_final/V1/master.wav --artwork 08_artwork/cover.png
python cover.py release work/demo/v001
```

第一条会自动复制同名音频和选定封面到 work/demo/ 顶层，第二条仅供补齐已有验收记录。未指定封面时可自动使用验收目录中唯一图片，多图需指定。仅有 preferred 不触发。若旧版副本冲突，先移走旧副本再重试。
