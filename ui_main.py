# -*- coding: utf-8 -*-
from __future__ import annotations
from typing import List, Tuple

from PyQt5.QtCore import Qt, QRectF, QTimer
from PyQt5.QtGui import QColor, QPen, QBrush, QPainter, QFont
from PyQt5.QtWidgets import (
	QWidget,
	QVBoxLayout,
	QHBoxLayout,
	QLabel,
	QLineEdit,
	QPushButton,
	QGraphicsView,
	QGraphicsScene,
	QTextEdit,
	QFormLayout,
	QDialog,
	QColorDialog,
	QComboBox,
	QMessageBox,
)

from data import LINES, LINE_COLORS
from subway_model import build_default_graph, SubwayGraph


class AddStationDialog(QDialog):
	"""添加站点（可加入现有线路或新建线路，支持选颜色）。"""
	def __init__(self, parent=None):
		super().__init__(parent)
		self.setWindowTitle("添加站点 / 新建线路")
		self._color = QColor("#e60012")

		layout = QFormLayout(self)
		self.line_combo = QComboBox(self)
		for name in sorted(LINE_COLORS.keys()):
			self.line_combo.addItem(name)
		self.line_combo.addItem("新建线路…")
		self.new_line_edit = QLineEdit(self)
		self.new_line_edit.setPlaceholderText("输入新线路名")
		self.new_line_edit.setEnabled(False)
		self.color_btn = QPushButton("选择颜色", self)
		self.color_btn.setEnabled(False)
		self.color_btn.clicked.connect(self._choose_color)
		self.color_preview = QLabel("    ")
		self.color_preview.setAutoFillBackground(True)
		self._update_preview()
		self.line_combo.currentIndexChanged.connect(self._on_line_changed)

		self.name_edit = QLineEdit(self)
		self.x_edit = QLineEdit(self)
		self.y_edit = QLineEdit(self)

		layout.addRow("线路:", self.line_combo)
		layout.addRow("新线路名:", self.new_line_edit)
		row = QHBoxLayout()
		row.addWidget(self.color_btn)
		row.addWidget(self.color_preview)
		wrap = QWidget(self)
		wrap.setLayout(row)
		layout.addRow("线路颜色:", wrap)
		layout.addRow("站点名:", self.name_edit)
		coord_row = QHBoxLayout()
		coord_row.addWidget(self.x_edit)
		coord_row.addWidget(QLabel(","))
		coord_row.addWidget(self.y_edit)
		coord_wrap = QWidget(self)
		coord_wrap.setLayout(coord_row)
		layout.addRow("坐标(X,Y):", coord_wrap)

		ok_btn = QPushButton("确定", self)
		ok_btn.clicked.connect(self.accept)
		layout.addRow(ok_btn)

	def _on_line_changed(self):
		text = self.line_combo.currentText()
		is_new = text == "新建线路…"
		self.new_line_edit.setEnabled(is_new)
		self.color_btn.setEnabled(is_new)
		if not is_new:
			self._color = QColor(LINE_COLORS.get(text, "#333333"))
			self._update_preview()

	def _choose_color(self):
		c = QColorDialog.getColor(self._color, self, "选择线路颜色")
		if c.isValid():
			self._color = c
			self._update_preview()

	def _update_preview(self):
		pal = self.color_preview.palette()
		pal.setColor(self.color_preview.backgroundRole(), self._color)
		self.color_preview.setPalette(pal)

	def get_data(self) -> Tuple[str, str, str, str, str, bool]:
		line_choice = self.line_combo.currentText()
		is_new = line_choice == "新建线路…"
		line_name = self.new_line_edit.text().strip() if is_new else line_choice
		return (
			line_name,
			self._color.name(),
			self.name_edit.text().strip(),
			self.x_edit.text().strip(),
			self.y_edit.text().strip(),
			is_new,
		)


class SubwayWidget(QWidget):
	def __init__(self):
		super().__init__()
		self.setWindowTitle("上海地铁换乘指南")
		self.graph: SubwayGraph = build_default_graph()

		self.scene = QGraphicsScene(self)
		self.view = QGraphicsView(self.scene, self)
		self.view.setRenderHint(QPainter.Antialiasing)
		self.scene_scale: float = 1.35
		self._last_path: List[str] | None = None
		
		# 动画相关属性
		self._animation_timer = QTimer()
		self._animation_timer.timeout.connect(self._animate_next_step)
		self._current_animation_path: List[str] | None = None
		self._animation_step = 0
		self._animation_speed = 200  # 毫秒

		self.start_input = QLineEdit(self)
		self.end_input = QLineEdit(self)
		self.search_btn = QPushButton("查询路线", self)
		self.search_btn.clicked.connect(self.on_search)
		self.add_station_btn = QPushButton("添加站点/线路", self)
		self.add_station_btn.clicked.connect(self.on_add_station)
		
		# 动画控制按钮
		self.animate_btn = QPushButton("动态显示", self)
		self.animate_btn.clicked.connect(self.on_start_animation)
		self.pause_btn = QPushButton("暂停", self)
		self.pause_btn.clicked.connect(self.on_pause_animation)
		self.pause_btn.setEnabled(False)
		self.reset_btn = QPushButton("重置", self)
		self.reset_btn.clicked.connect(self.on_reset_animation)
		self.reset_btn.setEnabled(False)
		# 坐标查询控件
		self.coord_query_input = QLineEdit(self)
		self.coord_query_input.setPlaceholderText("输入站名")
		self.coord_query_btn = QPushButton("查询坐标", self)
		self.coord_query_btn.clicked.connect(self.on_query_coord)
		self.coord_result_label = QLabel("", self)
		# 路径模式选择
		self.mode_combo = QComboBox(self)
		self.mode_combo.addItems(["时间最短", "换乘最少"])

		self.result_text = QTextEdit(self)
		self.result_text.setReadOnly(True)

		# 第一行：起点 终点 模式 查询线路 动态显示 暂停 重置
		top = QHBoxLayout()
		top.addWidget(QLabel("起点:"))
		top.addWidget(self.start_input)
		top.addWidget(QLabel("终点:"))
		top.addWidget(self.end_input)
		top.addWidget(QLabel("模式:"))
		top.addWidget(self.mode_combo)
		top.addWidget(self.search_btn)
		top.addWidget(self.animate_btn)
		top.addWidget(self.pause_btn)
		top.addWidget(self.reset_btn)
		
		# 第二行：站名 查询坐标 添加站点/线路
		top2 = QHBoxLayout()
		top2.addWidget(QLabel("站名:"))
		top2.addWidget(self.coord_query_input)
		top2.addWidget(self.coord_query_btn)
		top2.addWidget(self.coord_result_label)
		top2.addWidget(self.add_station_btn)

		layout = QVBoxLayout(self)
		layout.addLayout(top)
		layout.addLayout(top2)
		layout.addWidget(self.view)
		layout.addWidget(self.result_text)

		self.draw_network()

	def clear_scene(self):
		self.scene.clear()

	def _neighbors_direction(self, name: str) -> Tuple[float, float]:
		cx, cy = self.graph.positions[name]
		dx_sum, dy_sum = 0.0, 0.0
		neighbors = list(self.graph.adj.get(name, {}).keys())
		for nb in neighbors:
			nx, ny = self.graph.positions[nb]
			dx_sum += nx - cx
			dy_sum += ny - cy
		if dx_sum == 0 and dy_sum == 0:
			return 1.0, 0.0
		import math
		l = math.hypot(dx_sum, dy_sum)
		return dx_sum / l, dy_sum / l

	def _place_label(self, name: str, x: int, y: int, placed: List[QRectF], track_rects: List[QRectF]):
		text_item = self.scene.addText(name)
		font = QFont()
		font.setPointSize(6)
		text_item.setFont(font)
		text_item.setDefaultTextColor(Qt.black)
		br = text_item.boundingRect()
		w, h = br.width(), br.height()

		dx, dy = self._neighbors_direction(name)
		nx, ny = -dy, dx
		cands: List[Tuple[float, float]] = []
		for dist in (18, 24, 32, 40):
			px = x + nx * dist - w / 2
			py = y + ny * dist - h / 2
			cands.append((px, py))
		for step in (16, 22, 28, 36, 44):
			cands.extend([
				(x + step, y - h / 2),
				(x - w - step, y - h / 2),
				(x - w / 2, y - h - step),
				(x - w / 2, y + step),
				(x + step, y - h - step),
				(x + step, y + step),
				(x - w - step, y - h - step),
				(x - w - step, y + step),
			])

		pos = None
		for px, py in cands:
			rect = QRectF(px, py, w, h)
			# 与轨道和其他标签都不能相交
			if any(rect.intersects(r) for r in track_rects):
				continue
			if any(rect.intersects(r) for r in placed):
				continue
			pos = (px, py)
			placed.append(rect)
			break
		if pos is None:
			pos = (x + 12, y - h / 2)
			placed.append(QRectF(pos[0], pos[1], w, h))
		text_item.setPos(pos[0], pos[1])
		text_item.setZValue(10)

	def _scale_xy(self, x: int, y: int) -> Tuple[float, float]:
		return x * self.scene_scale, y * self.scene_scale

	def draw_network(self, highlight_path: List[str] = None, animation_step: int = None):
		self.clear_scene()
		track_rects: List[QRectF] = []
		# 画线路
		for line_name, stations in LINES.items():
			color = QColor(LINE_COLORS.get(line_name, "#333333"))
			pen = QPen(color, 3)
			for i in range(len(stations) - 1):
				_, ax, ay = stations[i]
				_, bx, by = stations[i + 1]
				ax_s, ay_s = self._scale_xy(ax, ay)
				bx_s, by_s = self._scale_xy(bx, by)
				line_item = self.scene.addLine(ax_s, ay_s, bx_s, by_s, pen)
				line_item.setZValue(0)
				# 记录加厚后的包围盒，避免标签遮挡轨道
				minx, maxx = (ax_s, bx_s) if ax_s <= bx_s else (bx_s, ax_s)
				miny, maxy = (ay_s, by_s) if ay_s <= by_s else (by_s, ay_s)
				margin = 8
				track_rects.append(QRectF(minx - margin, miny - margin, (maxx - minx) + 2 * margin, (maxy - miny) + 2 * margin))
		# 画站点
		r = 6
		for name, (x, y) in self.graph.positions.items():
			xs, ys = self._scale_xy(x, y)
			circ = self.scene.addEllipse(xs - r, ys - r, r * 2, r * 2, QPen(Qt.black), QBrush(Qt.white))
			circ.setZValue(5)
		# 标签放置（避免遮挡轨道与互相遮挡）
		placed: List[QRectF] = []
		for name, (x, y) in self.graph.positions.items():
			xs, ys = self._scale_xy(x, y)
			self._place_label(name, xs, ys, placed, track_rects)
		# 高亮路径（支持动画步骤）
		if highlight_path and len(highlight_path) > 1:
			hp_pen = QPen(QColor("#00aaff"), 6)
			hp_pen.setCapStyle(Qt.RoundCap)
			
			# 如果是动画模式，只显示到当前步骤
			end_index = len(highlight_path) - 1
			if animation_step is not None:
				end_index = min(animation_step, len(highlight_path) - 1)
			
			for i in range(end_index):
				a = highlight_path[i]
				b = highlight_path[i + 1]
				ax, ay = self.graph.positions[a]
				bx, by = self.graph.positions[b]
				ax_s, ay_s = self._scale_xy(ax, ay)
				bx_s, by_s = self._scale_xy(bx, by)
				hl = self.scene.addLine(ax_s, ay_s, bx_s, by_s, hp_pen)
				hl.setZValue(8)
			
			# 高亮当前到达的站点
			if animation_step is not None and animation_step <= len(highlight_path) - 1:
				current_station = highlight_path[animation_step]
				cx, cy = self.graph.positions[current_station]
				cx_s, cy_s = self._scale_xy(cx, cy)
				current_marker = self.scene.addEllipse(cx_s - 10, cy_s - 10, 20, 20, 
					QPen(QColor("#ff0000"), 3), QBrush(QColor("#ff0000")))
				current_marker.setZValue(10)

	def on_search(self):
		start = self.start_input.text().strip()
		end = self.end_input.text().strip()
		if not start or not end:
			return
		# 根据模式选择算法
		mode = self.mode_combo.currentText()
		if mode == "时间最短":
			path, minutes = self.graph.shortest_path_time(start, end, speed_px_per_min=25.0, transfer_penalty_min=10.0)
			transfers = None
		else:
			path, transfers, minutes = self.graph.shortest_path_min_transfers(start, end, speed_px_per_min=25.0, transfer_penalty_for_display_min=10.0)
		if not path:
			self.result_text.setText("未找到可达路径，请检查站名是否正确。")
			self._last_path = None
			self.draw_network()
			return
		segments = self.graph.describe_transfers(path)
		lines = []
		lines.append(f"起点: {start}")
		for idx, (line_name, s, e) in enumerate(segments):
			if s == e:
				continue
			lines.append(f"乘坐{line_name}: {s} → {e}")
			if idx < len(segments) - 1:
				# 下一段开始站就是换乘站
				next_start = segments[idx + 1][1]
				if next_start == e:
					lines.append(f"换乘站: {e}")
		lines.append(f"终点: {end}")
		# 汇总信息
		if mode == "时间最短":
			lines.append(f"预计总时间: {minutes:.1f} 分钟")
		else:
			lines.append(f"换乘次数: {transfers} 次  |  预计总时间: {minutes:.1f} 分钟")
		self.result_text.setText("\n".join(lines))
		self._last_path = path
		self.draw_network(path)

	def on_add_station(self):
		dlg = AddStationDialog(self)
		if dlg.exec_() == QDialog.Accepted:
			line_name, color_hex, station, x_text, y_text, is_new = dlg.get_data()
			if not station or not line_name:
				return
			# 如果新建线路，初始化颜色与序列
			if is_new and line_name not in LINES:
				LINES[line_name] = []
				LINE_COLORS[line_name] = color_hex
			# 颜色兜底
			LINE_COLORS.setdefault(line_name, color_hex)
			# 若站名已存在于其他线路，视为换乘站，复用既有坐标
			if station in self.graph.positions:
				x_used, y_used = self.graph.positions[station]
			else:
				# 新站必须提供有效坐标
				parsed = self._validate_and_parse_coords(x_text, y_text)
				if parsed is None:
					QMessageBox.warning(self, "无效请求", "坐标无效：请输入整数且在允许范围内。")
					return
				x_used, y_used = parsed
			# 数据结构更新（绘制与查询保持一致坐标）
			LINES.setdefault(line_name, []).append((station, x_used, y_used))
			self.graph.add_station(station, x_used, y_used, line_name)
			# 维护按线路顺序的序列，供“时间最短/换乘最少”算法使用
			seq = self.graph.line_sequences.setdefault(line_name, [])
			if not seq or seq[-1] != station:
				seq.append(station)
			# 与该线路前一站连边
			if len(seq) >= 2:
				a = seq[-2]
				b = seq[-1]
				self.graph._connect(a, b)
			self.draw_network(self._last_path)

	def on_query_coord(self):
		name = self.coord_query_input.text().strip()
		if not name:
			self.coord_result_label.setText("")
			return
		pos = self.graph.positions.get(name)
		if pos:
			x, y = pos
			self.coord_result_label.setText(f"({x}, {y})")
		else:
			self.coord_result_label.setText("未找到")

	def _validate_and_parse_coords(self, x_text: str, y_text: str) -> Tuple[int, int] | None:
		try:
			x = int(x_text)
			y = int(y_text)
		except Exception:
			return None
		# 动态范围：基于现有数据的最小/最大加上外延
		xs: List[int] = []
		ys: List[int] = []
		for stations in LINES.values():
			for _n, sx, sy in stations:
				xs.append(sx)
				ys.append(sy)
		if not xs or not ys:
			return (x, y)
		minx, maxx = min(xs), max(xs)
		miny, maxy = min(ys), max(ys)
		margin = 200
		if x < minx - margin or x > maxx + margin:
			return None
		if y < miny - margin or y > maxy + margin:
			return None
		return (x, y)
	
	def on_start_animation(self):
		"""开始路径动画"""
		if not self._last_path or len(self._last_path) < 2:
			QMessageBox.information(self, "提示", "请先查询一条路径")
			return
		
		self._current_animation_path = self._last_path[:]
		self._animation_step = 0
		self._animation_timer.start(self._animation_speed)
		
		# 更新按钮状态
		self.animate_btn.setEnabled(False)
		self.pause_btn.setEnabled(True)
		self.reset_btn.setEnabled(True)
		self.search_btn.setEnabled(False)  # 禁用查询按钮
		
		# 初始绘制
		self.draw_network(self._current_animation_path, self._animation_step)
	
	def on_pause_animation(self):
		"""暂停/继续动画"""
		if self._animation_timer.isActive():
			self._animation_timer.stop()
			self.pause_btn.setText("继续")
		else:
			self._animation_timer.start(self._animation_speed)
			self.pause_btn.setText("暂停")
	
	def on_reset_animation(self):
		"""重置动画"""
		self._animation_timer.stop()
		self._animation_step = 0
		self._current_animation_path = None
		
		# 更新按钮状态
		self.animate_btn.setEnabled(True)
		self.pause_btn.setEnabled(False)
		self.pause_btn.setText("暂停")
		self.reset_btn.setEnabled(False)
		self.search_btn.setEnabled(True)  # 重新启用查询按钮
		
		# 重新绘制完整路径
		self.draw_network(self._last_path)
	
	def _animate_next_step(self):
		"""动画下一步"""
		if not self._current_animation_path:
			return
		
		self._animation_step += 1
		
		if self._animation_step >= len(self._current_animation_path):
			# 动画完成
			self._animation_timer.stop()
			self.animate_btn.setEnabled(True)
			self.pause_btn.setEnabled(False)
			self.pause_btn.setText("暂停")
			self.search_btn.setEnabled(True)  # 动画完成后重新启用查询按钮
			return
		
		# 更新绘制
		self.draw_network(self._current_animation_path, self._animation_step)
