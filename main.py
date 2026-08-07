import sys
from PyQt6.QtWidgets import QApplication
from config_manager import ConfigManager
from gui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Motion Controller")

    config = ConfigManager()
    window = MainWindow(config)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
