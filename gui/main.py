"""Entry point for the CPU Scheduling Simulator GUI application."""

import os
import sys

GUI_DIR = os.path.dirname(os.path.abspath(__file__))
if GUI_DIR not in sys.path:
    sys.path.insert(0, GUI_DIR)

from simulator.config import C_EXE, GUI_DIR as _GUI_DIR, ROOT_DIR, log
from simulator.main_window import SchedulerApp


def main() -> None:
    """Log environment metadata and launch the Tkinter application."""
    log.debug("Python     : %s", sys.version)
    log.debug("Platform   : %s", sys.platform)
    log.debug("GUI dir    : %s", _GUI_DIR)
    log.debug("Root dir   : %s", ROOT_DIR)
    log.debug("C binary   : %s", C_EXE)
    log.debug("Exists     : %s", os.path.isfile(C_EXE))

    app = SchedulerApp()
    app.mainloop()


if __name__ == "__main__":
    main()
