# -*- coding: utf-8 -*-
from __future__ import annotations
from typing import Dict, List, Tuple, Optional
from collections import defaultdict

from data import LINES

Station = str
LineName = str


class SubwayGraph:
	"""Graph model for the subway.

	- Each station is a node. Consecutive stations on the same line are
	  connected with an undirected edge.
	- Edge weight is Euclidean distance in the given coordinate space.
	- Transfer cost is modeled at routing time (for time-based and transfer-min modes).
	"""

	def __init__(self) -> None:
		self.positions: Dict[Station, Tuple[int, int]] = {}
		self.station_to_lines: Dict[Station, List[LineName]] = defaultdict(list)
		self.adj: Dict[Station, Dict[Station, float]] = defaultdict(dict)
		self.line_sequences: Dict[LineName, List[Station]] = {}
		self.line_edge_dist: Dict[Tuple[LineName, Station, Station], float] = {}

	# ---------- Build / Update ----------
	def seed_from_lines(self, lines: Dict[LineName, List[Tuple[Station, int, int]]]) -> None:
		for line_name, stations in lines.items():
			self.add_line(line_name, stations)

	def add_line(self, line_name: LineName, stations: List[Tuple[Station, int, int]]) -> None:
		if len(stations) == 0:
			return
		# add stations
		seq: List[Station] = []
		for station, x, y in stations:
			self.add_station(station, x, y, line_name)
			seq.append(station)
		self.line_sequences[line_name] = seq
		# connect consecutive stations
		for i in range(len(stations) - 1):
			a, ax, ay = stations[i]
			b, bx, by = stations[i + 1]
			w = self._connect(a, b)
			self.line_edge_dist[(line_name, a, b)] = w
			self.line_edge_dist[(line_name, b, a)] = w

	def add_station(self, station: Station, x: int, y: int, line_name: Optional[LineName] = None) -> None:
		if station not in self.positions:
			self.positions[station] = (x, y)
		if line_name and line_name not in self.station_to_lines[station]:
			self.station_to_lines[station].append(line_name)

	def _connect(self, a: Station, b: Station) -> float:
		ax, ay = self.positions[a]
		bx, by = self.positions[b]
		w = ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5
		self.adj[a][b] = w
		self.adj[b][a] = w
		return w

	# ---------- Query / Routing ----------
	def shortest_path(self, start: Station, goal: Station) -> List[Station]:
		if start not in self.positions or goal not in self.positions:
			return []
		# Dijkstra on station graph minimizing geometric distance
		import heapq

		dist: Dict[Station, float] = defaultdict(lambda: float("inf"))
		prev: Dict[Station, Optional[Station]] = {}
		dist[start] = 0.0
		pq: List[Tuple[float, Station]] = [(0.0, start)]
		visited = set()

		while pq:
			d, u = heapq.heappop(pq)
			if u in visited:
				continue
			visited.add(u)
			if u == goal:
				break
			for v, w in self.adj[u].items():
				nd = d + w
				if nd < dist[v]:
					dist[v] = nd
					prev[v] = u
					heapq.heappush(pq, (nd, v))

		if goal not in prev and start != goal:
			return []

		# Reconstruct
		path: List[Station] = [goal]
		cur = goal
		while cur != start:
			cur = prev.get(cur)
			if cur is None:
				return []
			path.append(cur)
		path.reverse()
		return path

	def _edge_lines(self, a: Station, b: Station) -> List[LineName]:
		lines_a = set(self.station_to_lines.get(a, []))
		lines_b = set(self.station_to_lines.get(b, []))
		both = list(lines_a & lines_b)
		if not both:
			both = list(lines_a or lines_b)
		return both

	def describe_transfers(self, path: List[Station]) -> List[Tuple[LineName, Station, Station]]:
		if not path:
			return []
		segments: List[Tuple[LineName, Station, Station]] = []
		i = 0
		while i < len(path) - 1:
			a = path[i]
			b = path[i + 1]
			lines_ab = self._edge_lines(a, b)
			current_line = lines_ab[0] if lines_ab else "未知线路"
			seg_start = a
			j = i + 1
			while j < len(path) - 1:
				u = path[j]
				v = path[j + 1]
				if current_line in self._edge_lines(u, v):
					j += 1
				else:
					break
			seg_end = path[j]
			segments.append((current_line, seg_start, seg_end))
			i = j
		return segments

	# ---------- Advanced routing ----------
	def _segment_time(self, a: Station, b: Station, speed_px_per_min: float) -> float:
		w = self.adj[a].get(b)
		if w is None:
			ax, ay = self.positions[a]
			bx, by = self.positions[b]
			w = ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5
		return w / max(speed_px_per_min, 1e-6)

	def shortest_path_time(self, start: Station, goal: Station, speed_px_per_min: float = 120.0, transfer_penalty_min: float = 5.0) -> Tuple[List[Station], float]:
		"""Minimize total time = sum(segment_time) + transfers * penalty, using expanded (station,line) state graph."""
		if start not in self.positions or goal not in self.positions:
			return [], 0.0
		import heapq

		# Build initial frontier for all lines passing through start
		start_states: List[Tuple[Station, LineName]] = []
		for ln in self.station_to_lines.get(start, []):
			start_states.append((start, ln))
		if not start_states:
			# fallback: treat as single unnamed line
			start_states.append((start, ""))

		# Dijkstra on expanded states
		dist: Dict[Tuple[Station, LineName], float] = defaultdict(lambda: float("inf"))
		prev: Dict[Tuple[Station, LineName], Optional[Tuple[Station, LineName]]] = {}
		pq: List[Tuple[float, Tuple[Station, LineName]]] = []
		for s in start_states:
			dist[s] = 0.0
			pq.append((0.0, s))
		heapq.heapify(pq)

		goal_state: Optional[Tuple[Station, LineName]] = None
		visited = set()
		while pq:
			cur_cost, state = heapq.heappop(pq)
			if state in visited:
				continue
			visited.add(state)
			station, line = state
			if station == goal:
				goal_state = state
				break
			# Move along the same line
			if line:
				seq = self.line_sequences.get(line, [])
				if station in seq:
					idx = seq.index(station)
					for nb_idx in (idx - 1, idx + 1):
						if 0 <= nb_idx < len(seq):
							next_station = seq[nb_idx]
							seg_t = self._segment_time(station, next_station, speed_px_per_min)
							ns = (next_station, line)
							nd = cur_cost + seg_t
							if nd < dist[ns]:
								dist[ns] = nd
								prev[ns] = state
								heapq.heappush(pq, (nd, ns))
			# Transfers at the same station
			for ln2 in self.station_to_lines.get(station, []):
				if ln2 == line:
					continue
				ns = (station, ln2)
				nd = cur_cost + transfer_penalty_min
				if nd < dist[ns]:
					dist[ns] = nd
					prev[ns] = state
					heapq.heappush(pq, (nd, ns))

		if goal_state is None:
			return [], 0.0

		# Reconstruct station path
		states_path: List[Tuple[Station, LineName]] = []
		cur = goal_state
		while True:
			states_path.append(cur)
			if cur in start_states:
				break
			cur = prev.get(cur)
			if cur is None:
				break
		states_path.reverse()
		station_path: List[Station] = []
		for s, _ln in states_path:
			if not station_path or station_path[-1] != s:
				station_path.append(s)
		return station_path, dist[goal_state]

	def shortest_path_min_transfers(self, start: Station, goal: Station, speed_px_per_min: float = 120.0, transfer_penalty_for_display_min: float = 5.0) -> Tuple[List[Station], int, float]:
		"""Minimize number of transfers; tie-break by total travel time (no transfer penalty in optimization). Returns (path, num_transfers, est_total_minutes_with_penalty_for_display)."""
		if start not in self.positions or goal not in self.positions:
			return [], 0, 0.0
		import heapq

		start_states: List[Tuple[Station, LineName]] = []
		for ln in self.station_to_lines.get(start, []):
			start_states.append((start, ln))
		if not start_states:
			start_states.append((start, ""))

		Cost = Tuple[int, float]  # (transfers, time_without_penalty)
		best: Dict[Tuple[Station, LineName], Cost] = defaultdict(lambda: (10**9, float("inf")))
		prev: Dict[Tuple[Station, LineName], Optional[Tuple[Station, LineName]]] = {}
		pq: List[Tuple[Cost, Tuple[Station, LineName]]] = []
		for s in start_states:
			best[s] = (0, 0.0)
			pq.append(((0, 0.0), s))
		heapq.heapify(pq)

		goal_state: Optional[Tuple[Station, LineName]] = None
		visited = set()
		while pq:
			(cur_cost, state) = heapq.heappop(pq)
			if state in visited:
				continue
			visited.add(state)
			station, line = state
			if station == goal:
				goal_state = state
				break
			# Along same line
			if line:
				seq = self.line_sequences.get(line, [])
				if station in seq:
					idx = seq.index(station)
					for nb_idx in (idx - 1, idx + 1):
						if 0 <= nb_idx < len(seq):
							next_station = seq[nb_idx]
							seg_t = self._segment_time(station, next_station, speed_px_per_min)
							new_cost: Cost = (cur_cost[0], cur_cost[1] + seg_t)
							ns = (next_station, line)
							if new_cost < best[ns]:
								best[ns] = new_cost
								prev[ns] = state
								heapq.heappush(pq, (new_cost, ns))
			# Transfer edges
			for ln2 in self.station_to_lines.get(station, []):
				if ln2 == line:
					continue
				ns = (station, ln2)
				new_cost = (cur_cost[0] + 1, cur_cost[1])
				if new_cost < best[ns]:
					best[ns] = new_cost
					prev[ns] = state
					heapq.heappush(pq, (new_cost, ns))

		if goal_state is None:
			return [], 0, 0.0

		# Reconstruct
		states_path: List[Tuple[Station, LineName]] = []
		cur = goal_state
		while True:
			states_path.append(cur)
			if cur in start_states:
				break
			cur = prev.get(cur)
			if cur is None:
				break
		states_path.reverse()
		station_path: List[Station] = []
		for s, _ln in states_path:
			if not station_path or station_path[-1] != s:
				station_path.append(s)
		transfers = best[goal_state][0]
		minutes = best[goal_state][1] + transfers * transfer_penalty_for_display_min
		return station_path, transfers, minutes


def build_default_graph() -> SubwayGraph:
	g = SubwayGraph()
	g.seed_from_lines(LINES)
	return g
