# -*- coding: utf-8 -*-
import sys
from PyQt5.QtWidgets import QApplication
from ui_main import SubwayWidget


def main():
	app = QApplication(sys.argv)
	w = SubwayWidget()
	w.showMaximized()
	sys.exit(app.exec_())


if __name__ == "__main__":	
	main()
