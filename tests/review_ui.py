"""Optional offline Chromium check using PySide6 WebEngine and FFmpeg. Synthetic signals only."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --autoplay-policy=no-user-gesture-required")
from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_workflow import Fixture, wf, editable
import review


def signal(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    subprocess.run([os.getenv("FFMPEG") or shutil.which("ffmpeg"), "-v", "error", "-n", "-f", "lavfi",
                    "-i", f"sine=f={200 + 40*value}:d=1", "-ac", "2", path], check=True)


def fixture(test):
    test.base()
    for tag, pitch, gain in (("V14", 61, 1), ("V15B", 62, .45)):
        wf.create(test.job / f"04_sv2/demo_{tag}_demo.svp", editable(pitch))
        for folder in ("05_render", "06_mix"):
            path = test.job / folder / f"demo_{tag}_demo.wav"
            path.parent.mkdir(exist_ok=True)
            filt = "volume=" + str(gain if folder == "05_render" else gain*.75)
            subprocess.run([os.getenv("FFMPEG") or shutil.which("ffmpeg"), "-v", "error", "-n", "-f", "lavfi",
                            "-i", "sine=f=480:d=1", "-af", filt + ",afade=in:d=0.3,afade=out:st=0.6:d=0.4",
                            "-ar", "48000", path], check=True)
    test.cli("select-project", "--project", "04_sv2/demo_V14_demo.svp")
    plan = "03_analysis/ui.json"
    wf.create(test.job / plan, dict(title="示例曲 · 分段对照", candidates=["V15B"],
              sections=[dict(title="主歌 · 连读", start=.25, end=.65, previewIn=.05, previewOut=.95,
                             change="减轻过渡元音，让重音落在词组末尾。", listen="快句的咬字是否还清晰？"),
                        dict(title="副歌 · 尾音", start=.5, end=.8, change="比较尾音收束。")]))
    return Path(review.build(test.flow(), plan)["page"])


def run(test):
    page_path = fixture(test)
    app = QApplication([])
    profile = QWebEngineProfile()
    view = QWebEngineView()
    view.setPage(QWebEnginePage(profile, view))
    view.page().setAudioMuted(True)
    view.resize(1152, 950)
    view.show()

    def wait(ms):
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def js(expr):
        loop = QEventLoop()
        results = []

        def done(result):
            results.append(result)
            loop.quit()
        view.page().runJavaScript("JSON.stringify((()=>{" + expr + "})())", done)
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        assert results and results[0], expr
        return json.loads(results[0])

    def download(request):
        request.setDownloadDirectory(str(test.job / "03_analysis"))
        request.setDownloadFileName("feedback.json")
        request.accept()

    profile.downloadRequested.connect(download)
    loaded = []
    view.loadFinished.connect(loaded.append)
    view.load(QUrl.fromLocalFile(str(page_path)))
    for _ in range(100):
        if loaded:
            break
        wait(100)
    assert loaded == [True], loaded
    wait(200)
    assert js('return [rows.length,source,mode,audio.loop,audio.volume,$("match").checked]') == [
        2, "V14", "dry", True, 1, False]
    assert js('$("seek").value=.35;$("seek").oninput();$("versions").children[2].click();return source') == "V15B"
    wait(120)
    assert js('return Math.abs(audio.currentTime-.35)<.02 && audio.readyState>=2')
    assert js('$("mix").click();$("versions").children[0].click();return [mode,source]') == ["mix", "原唱"]
    wait(120)
    assert js('return Math.abs(audio.currentTime-.35)<.02')
    assert js('$("versions").children[1].click();$("match").click();return audio.volume<1')
    assert js('$("answer").children[1].click();$("note").value="保留弹性";$("note").oninput();'
              '$("match").click();return audio.volume===1 && answers[0].matched')
    if os.environ.get("REVIEW_SCREENSHOT"):
        wait(200)
        view.grab().save(os.environ["REVIEW_SCREENSHOT"])
    assert js('$("play").click();return true')
    wait(170)
    assert js('return !audio.paused && audio.currentTime>.36')
    assert js('$("dry").click();return mode==="dry"')
    wait(140)
    assert js('return !audio.paused')
    assert js('$("loop").click();$("next").click();return !audio.loop && index===1 && audio.paused')
    assert js('return $("match").disabled && !$("match").checked')
    view.resize(390, 844)
    wait(150)
    assert js('return document.documentElement.scrollWidth<=innerWidth')
    assert js('$("prev").click();$("export").click();return $("note").value') == "保留弹性"
    for _ in range(50):
        if (test.job / "03_analysis/feedback.json").is_file():
            break
        wait(100)
    answer = review.read_feedback(test.flow(), "03_analysis/feedback.json")["answers"][0]
    assert answer == dict(id=1, pick="V15B", note="保留弹性", mode="mix", matched=True)
    view.close()
    view.deleteLater()
    wait(50)
    app.quit()


if __name__ == "__main__":
    test = Fixture()
    with patch("test_workflow.wav", signal):
        test.setUp()
        try:
            run(test)
        finally:
            test.doCleanups()
    print("PASS: offline review UI, muted synthetic audio and JSON download.")
