"""Settings diagnostics run inline (no QMessageBox) with the real API."""
from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("OVITO_STUDIO_AGENT_DATA", tempfile.mkdtemp(prefix="ovito-agent-settings-"))

from PySide6 import QtCore, QtWidgets

from ovito_studio.agent.service import default_config
from ovito_studio.ui.agent_dialog import AgentSettingsDialog


def main() -> int:
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    dialog = AgentSettingsDialog(default_config())
    dialog.show()
    app.processEvents()
    assert dialog.advanced.isHidden()
    dialog.advanced_toggle.setChecked(True)
    assert dialog.advanced.isVisible()

    dialog.btn_test_text.click()
    loop = QtCore.QEventLoop()
    deadline = QtCore.QElapsedTimer()
    deadline.start()

    def poll():
        text = dialog.diag_result.text()
        if text.startswith(("✓", "✕")) or deadline.elapsed() > 160_000:
            loop.quit()

    timer = QtCore.QTimer()
    timer.timeout.connect(poll)
    timer.start(300)
    loop.exec()
    timer.stop()
    app.processEvents()

    result = dialog.diag_result.text()
    ok = result.startswith("✓")
    assert dialog.btn_test_text.isEnabled(), "diagnostic buttons must be re-enabled"
    print(f"diagnostic={result!r}")
    print("PASS: inline diagnostics returned without a modal dialog" if ok
          else "FAIL: inline diagnostics did not succeed")
    dialog.close()
    app.quit()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())