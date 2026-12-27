@echo off
setlocal
set "root=%~dp0..\.local\vocal2midi\Vocal2Midi-main"
set "m=%root%\models"
if /i "%~1"=="--gui" (
    pushd "%root%" || exit /b 1
    "%~dp0..\.local\vocal2midi\full\Scripts\python.exe" app_fluent.py
    if errorlevel 1 (popd & exit /b 1)
    popd
    exit /b 0
)
"%~dp0..\.local\vocal2midi\full\Scripts\python.exe" "%root%\scripts\auto_lyric_cli.py" --game-model "%m%\GAME-1.0-medium-ggml" --asr-model "%m%\Qwen3-ASR-1.7B-dml" --tifa-model "%m%\tifa-1.0-onnx" --hfa-model "%m%\1218_hfa_model_new_dict" --phoneme-asr-model "%m%\romajiASR" --pinyin-asr-model "%m%\pinyinASR" --kashi-g2p-model "%m%\kashi-g2p-onnx" --rmvpe-model "%m%\RMVPE" %*
exit /b %errorlevel%
