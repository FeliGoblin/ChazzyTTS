import re
import sys
import vlc
import logging
import asyncio
from qasync import QEventLoop

from PySide6.QtGui import (
    QColorConstants,
    QFont,
    QFontDatabase,
    QIcon,
    QKeyEvent,
    QMouseEvent,
)
from PySide6.QtCore import QSize, Qt, QTimer, QPointF, QMetaObject, Slot

from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QMainWindow,
    QProxyStyle,
    QPushButton,
    QStyle,
    QWidget,
    QSizePolicy,
    QHBoxLayout,
    QVBoxLayout,
    QMenu,
    QTabBar,
)
from azure.cognitiveservices.speech import (
    SpeechConfig,
    SpeechSynthesizer,
    Connection,
    SpeechSynthesisOutputFormat,
    AudioDataStream,
    ResultReason,
    CancellationReason,
)

from const import (
    Const,
    Layout,
    Emotion,
    Voice,
    FIXES,
    PRONUNCIATIONS,
)

logging.basicConfig(level=logging.INFO)
_LOGGER = logging.getLogger("TTS")


class MainWindow(QMainWindow):
    """Application window."""

    def __init__(self, app):
        super().__init__()
        self.app: QApplication = app
        self.setWindowTitle("Text to Speech")
        self.start_pos: QPointF | None = None

        # VLC
        self.player = vlc.MediaPlayer()

        # Azure
        self.speech_synthesizer: SpeechSynthesizer | None = None
        self.tts_voice: str = Voice.EN_DEREK
        self.setup_synthesis()

        # Widgets
        self.emote_tabs = QTabBar()
        self.input_text: QLineEdit | None = None

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        emotions, text = (
            QHBoxLayout(),
            QHBoxLayout(),
        )

        def make_button(
            text: str = "",
            icon: str | QIcon | None = None,
            size: tuple | None = None,
            tooltip=None,
            click=None,
            min_size: tuple | None = None,
        ):
            btn = QPushButton(text)
            if icon:
                btn.setIcon(QIcon(icon) if isinstance(icon, str) else icon)
            if size:
                btn.setIconSize(QSize(*size))
                btn.setFixedSize(*size)
            if tooltip:
                btn.setToolTip(tooltip)
            if min_size:
                btn.setMinimumSize(*min_size)
            if click:
                btn.clicked.connect(click)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            return btn

        font = self.emote_tabs.font()
        font.setPointSize(11)
        self.emote_tabs.setFont(font)        
        self.emote_tabs.setStyle(TightTabStyle(self.emote_tabs.style()))

        # Emotions
        for emote in Emotion:
            self.emote_tabs.addTab(
                str(emote.value.get(Const.LABEL) or ""),
            )

        self.emote_tabs.currentChanged.connect(self.update_tab_colours)
        self.update_tab_colours(self.emote_tabs.currentIndex())

        emotions.addWidget(self.emote_tabs)

        # Text Input
        self.input_text = QLineEdit()
        self.input_text.setMinimumSize(340, 30)
        self.input_text.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.input_text.setMouseTracking(True)
        text.addWidget(self.input_text)

        # Stop & Repeat Buttons
        text.addWidget(make_button("Stop", size=(50, 30), click=self.stop))
        text.addWidget(
            make_button(
                "Repeat", size=(60, 30), click=lambda: self.play(Const.TTS_FILE, Const.MAIN_CHANNEL)
            )
        )

        # Layout Stuff
        layout.addLayout(emotions)
        layout.addLayout(text)

        widget = QWidget()
        widget.setLayout(layout)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setFixedSize(
            QSize(Layout.FIXED_WIDTH, Layout.FIXED_ROW_HEIGHT * Layout.DEFAULT_ROWS)
        )
        self.setCentralWidget(widget)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)

        # Context Menu
        self.context_menu = QMenu(self)
        self.context_menu.addAction("Exit").triggered.connect(
            lambda: asyncio.create_task(self.shutdown())
        )


    def update_tab_colours(self, index):
        for i in range(self.emote_tabs.count()):
            self.emote_tabs.setTabTextColor(i, QColorConstants.DarkGray)
        if index >= 0:
            self.emote_tabs.setTabTextColor(index, QColorConstants.White)

    # ------------------------------
    # LineEdit Information Text
    # ------------------------------

    async def set_progress_message(self, text: str = "", show_for: float = 0) -> None:
        """Put a non-interactive message in the text input area to show status and progress messages.
        Optionally show message for set amount of seconds before returning to default."""

        _LOGGER.info("Setting the line-edit placeholder to: %s", text)
        if self.input_text is not None:
            self.input_text.setPlaceholderText(text)
        if show_for:
            await asyncio.sleep(show_for)
            await self.set_progress_message()

    # ------------------------------
    # VLC Media Player
    # ------------------------------

    def play(self, file: str, channel: str) -> None:
        """Play audio file."""
        if self.player is None:
            _LOGGER.error("Cannot play audio: VLC media player is unavailable")
            asyncio.create_task(self.set_progress_message("Cannot play audio: VLC media player is unavailable"))
            return
        self.player.pause()
        self.player.set_media(vlc.Media(file))
        self.player.audio_output_device_set(None, channel)
        _LOGGER.info("Playing audio file (%s) on %s", file, Const(channel).name)
        asyncio.create_task(self.set_progress_message("Playing audio", 2))
        self.player.play()

    def stop(self) -> None:
        """Stop the player."""
        _LOGGER.info("Stopping the player")
        if self.player is not None:
            self.player.stop()
            asyncio.create_task(self.set_progress_message("Stopped audio", 2))


    # ------------------------------
    # Azure Text to Speech
    # ------------------------------

    def setup_synthesis(self) -> None:
        """Configure and connect to Azure TTS."""
        speech_config = SpeechConfig(
            subscription=Const.API_KEY, region=Const.API_REGION
        )
        speech_config.set_speech_synthesis_output_format(
            SpeechSynthesisOutputFormat.Riff24Khz16BitMonoPcm
        )
        self.speech_synthesizer = SpeechSynthesizer(
            speech_config=speech_config, audio_config=None
        )
        _LOGGER.info("Connecting to Azure TTS")
        connection = Connection.from_speech_synthesizer(self.speech_synthesizer)
        connection.open(True)
        _LOGGER.info("Connected!")

    @Slot()
    def clear_text_input(self):
        if self.input_text is not None:
            self.input_text.clear()

    async def text_to_speech(
        self, input_text: str, channel: str, *, create_custom_macro: bool = False
    ) -> None:
        """Synthesize speech and play it on selected channel.

        Optionally create the custom macro without playing it.
        """

        # text_to_speech() not in GUI thread, so interact with widget with invokeMethod
        QMetaObject.invokeMethod(self, "clear_text_input")

        _LOGGER.info("Fixing typing mistakes")
        for mistake, fix in FIXES.items():
            input_text = re.sub(mistake, fix, input_text, flags=re.IGNORECASE)

        # Differentiate Azure TTS input from the written text.
        tts_input = input_text

        _LOGGER.info("Fixing pronunciations")
        for mispronounced, repronounced in PRONUNCIATIONS.items():
            tts_input = re.sub(
                mispronounced, repronounced, tts_input, flags=re.IGNORECASE
            )

        # SSML creation.
        tts_ssml = (
            '<speak xmlns="http://www.w3.org/2001/10/synthesis" xmlns:mstts="http://www.w3.org/2001/mstts" '
            + 'xmlns:emo="http://www.w3.org/2009/10/emotionml" version="1.0" xml:lang="en-US">'
            + f'<voice name="{self.tts_voice}"><mstts:express-as style="{self.emote_tabs.tabText(self.emote_tabs.currentIndex()).lower()}" styledegree="1">'
            + f'<prosody rate="{Const.TTS_RATE}%" pitch="{Const.TTS_PITCH}%">{tts_input}</prosody>'
            + "</mstts:express-as></voice></speak>"
        )

        if self.speech_synthesizer is None:
            _LOGGER.error("Cannot synthesize speech: Azure TTS is unavailable")
            await self.set_progress_message("Cannot synthesize speech: Azure TTS is unavailable")
            return

        tts_result = await asyncio.to_thread(
            self.speech_synthesizer.speak_ssml_async(tts_ssml).get
        )
        if tts_result is None:
            _LOGGER.error("Speech synthesis returned no result")
            await self.set_progress_message("Speech synthesis returned no result")
            return

        if tts_result.reason == ResultReason.Canceled:
            cancellation_details = tts_result.cancellation_details
            _LOGGER.warning(
                "Speech synthesis canceled: %s", cancellation_details.reason
            )
            await self.set_progress_message(f"Speech synthesis canceled: {cancellation_details.reason}")
            if cancellation_details.reason == CancellationReason.Error:
                if cancellation_details.error_details:
                    _LOGGER.error(
                        "Error details: %s", cancellation_details.error_details
                    )
                    await self.set_progress_message(f"Error details: {cancellation_details.error_details}")
            return

        # Save speech to memory.
        tts_stream = AudioDataStream(tts_result)

        tts_stream.save_to_wav_file(Const.TTS_FILE)
        _LOGGER.info("Saved speech file: %s", Const.TTS_FILE)
        await self.set_progress_message(f"Saved speech file: {Const.TTS_FILE}")
        self.last_tts_text = input_text
        self.play(Const.TTS_FILE, channel)


    # ------------------------------
    # Event managers
    # ------------------------------

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Detect when Return or Shift + Return is pressed."""
        if event.key() == Qt.Key.Key_Return:
            if event.modifiers() == Qt.KeyboardModifier.ShiftModifier:
                _LOGGER.info(
                    "Shift + Return pressed, stopping player."
                )
                self.stop()
            elif self.input_text is not None and self.input_text.text():
                _LOGGER.info("Return pressed for main mic channel")
                asyncio.create_task(
                    self.text_to_speech(self.input_text.text(), Const.MAIN_CHANNEL)
                )
            else:
                _LOGGER.info("Return pressed with no text input.")

    def contextMenuEvent(self, event: QMouseEvent) -> None:
        """Detect right-clicks to show the context menu."""
        _LOGGER.info("Opening context menu")
        self.context_menu.exec(event.globalPos())

    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self.start_pos = event.globalPosition() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.start_pos is not None:
            new_pos = event.globalPosition() - self.start_pos
            self.move(new_pos.toPoint())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.start_pos = None
        super().mouseReleaseEvent(event)

    def closeEvent(self, event):
        """Override window close to ensure async shutdown is triggered."""
        asyncio.create_task(self.shutdown())  # fire off coroutine safely
        super().closeEvent(event)

    # ------------------------------
    # Shutting down
    # ------------------------------

    def exit_app(self):
        asyncio.create_task(self.shutdown())

    async def shutdown(self):
        """Disconnect from OBS and clean up."""
        _LOGGER.info("Shutting down...")
        await self.set_progress_message("Shutting down...")
        self.stop()
        QTimer.singleShot(0, self.app.quit)

class TightTabStyle(QProxyStyle):
    def pixelMetric(self, metric, option=None, widget=None):
        if metric == QStyle.PixelMetric.PM_TabBarTabHSpace:
            return 8    # total extra horizontal space per tab
        return super().pixelMetric(metric, option, widget)


def setup_event_loop(app):
    """Starting the event loop."""
    # from PySide6.QtAsyncio import QAsyncioEventLoop
    # loop = QAsyncioEventLoop(app)
    loop = QEventLoop(
        app
    )  # Remove this line and uncomment above if switching to QtAsyncio
    # asyncSlot() may need changing as well..
    asyncio.set_event_loop(loop)
    return loop


def main():
    app = QApplication(sys.argv)
    QFontDatabase.addApplicationFont(
        "PTN77F.ttf"  # font from https://github.com/desero/pt-sans
    )
    app.setFont(QFont("PT Sans"))
    app.setStyle("Fusion")

    window = MainWindow(app)
    window.show()

    loop = setup_event_loop(app)

    with loop:
        _LOGGER.info("Starting event loop...")
        try:
            loop.run_forever()
        finally:
            _LOGGER.info("Loop stopped. Cleaning up...")
            pending = asyncio.all_tasks(loop)
            for task in pending:
                task.cancel()
            loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            loop.close()


if __name__ == "__main__":
    main()
