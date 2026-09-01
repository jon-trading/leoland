extends Node3D

@onready var http = $HTTPRequest
@onready var map = $Map

var stations_dict = {}
var route_order = [
	"leoland_central", "leoland_west", "gatesford", "leoland_city_airport", "kn_berta",
	"leoland_bridge", "bridgeford", "moorstone", "seven_ways", "killington", "wethersfield",
	"woop", "proton", "hamilton", "darnton", "yarnton_by_darnton", "littledale", "peverley",
	"overton", "everly", "glorious_knight", "newcombe", "crookhorn", "exford", "langstone",
	"jernton", "wolldon", "tact_airfield", "grey_hill", "tact_east", "tact_central"
]
@export var api_base = "https://leoland.jon-trading.com/api/"

var train_progress = 0.0
var rail_points_3d: Array[Vector3] = []

func _ready():
	http.request(api_base + "stations/?as_user=jon@jon-trading.com")

func _process(delta):
	train_progress += delta * 0.25
	if train_progress > 1.0:
		train_progress = 0.0
	if not stations_dict.is_empty() and rail_points_3d.size() > 0:
		_update_trains_3d()

func _on_http_request_request_completed(result, response_code, headers, body):
	if response_code == 200:
		var json = JSON.parse_string(body.get_string_from_utf8())
		if json:
			stations_dict = {}
			for s in json:
				stations_dict[s.key] = s
			draw_map_3d()
	else:
		print("API error: ", response_code)

func draw_map_3d():
	for child in map.get_children():
		child.queue_free()

	if stations_dict.is_empty():
		return

	# Leoland island land (flat 3D plane for geography base)
	var land = MeshInstance3D.new()
	land.mesh = PlaneMesh.new()
	land.mesh.size = Vector2(820, 340)
	var land_mat = StandardMaterial3D.new()
	land_mat.albedo_color = Color(0.18, 0.49, 0.2)
	land.material_override = land_mat
	land.position = Vector3(0, 0, 0)
	map.add_child(land)

	# Simple sea plane
	var sea = MeshInstance3D.new()
	sea.mesh = PlaneMesh.new()
	sea.mesh.size = Vector2(1000, 400)
	var sea_mat = StandardMaterial3D.new()
	sea_mat.albedo_color = Color(0.1, 0.25, 0.45)
	sea.material_override = sea_mat
	sea.position = Vector3(0, -1, 20)
	map.add_child(sea)

	# Hills for 3D feel (using boxes)
	var hill1 = MeshInstance3D.new()
	hill1.mesh = BoxMesh.new()
	hill1.mesh.size = Vector3(160, 8, 70)
	var h1_mat = StandardMaterial3D.new()
	h1_mat.albedo_color = Color(0.22, 0.55, 0.24)
	hill1.material_override = h1_mat
	hill1.position = Vector3(-180, 4, -40)
	map.add_child(hill1)

	var hill2 = MeshInstance3D.new()
	hill2.mesh = BoxMesh.new()
	hill2.mesh.size = Vector3(130, 6, 60)
	var h2_mat = StandardMaterial3D.new()
	h2_mat.albedo_color = Color(0.3, 0.65, 0.28)
	hill2.material_override = h2_mat
	hill2.position = Vector3(140, 3, 10)
	map.add_child(hill2)

	# Compute 3D rail points (same geography as web Three.js version, centered)
	rail_points_3d.clear()
	for i in range(route_order.size()):
		var station = stations_dict.get(route_order[i], {})
		if station.get("map_x") != null and station.get("map_z") != null:
			rail_points_3d.append(Vector3(float(station["map_x"]), 3, float(station["map_z"])))
		else:
			var t = i / float(route_order.size() - 1)
			var x = 85 + t * 640 - 400
			var z = -(105 + sin(t * PI * 1.05) * 48 + sin(t * 2.8) * 9) + 170
			rail_points_3d.append(Vector3(x, 3, z))

	# Draw rail as connected thin boxes (3D tubes approx)
	for i in range(rail_points_3d.size() - 1):
		var p1 = rail_points_3d[i]
		var p2 = rail_points_3d[i + 1]
		var mid = (p1 + p2) / 2.0
		var length = p1.distance_to(p2)
		var rail_seg = MeshInstance3D.new()
		rail_seg.mesh = BoxMesh.new()
		rail_seg.mesh.size = Vector3(length, 1.5, 4)
		var rail_mat = StandardMaterial3D.new()
		rail_mat.albedo_color = Color(0.35, 0.32, 0.3)
		rail_seg.material_override = rail_mat
		rail_seg.position = mid
		# Orient to path
		var dir = (p2 - p1).normalized()
		rail_seg.look_at(mid + dir, Vector3.UP)
		map.add_child(rail_seg)

	# Stations as 3D cylinders
	for i in range(route_order.size()):
		var key = route_order[i]
		var st = stations_dict.get(key, {"name": key.capitalize(), "pax_per_year_m": 12, "depot_tier": "medium"})
		var pos = rail_points_3d[i]
		var pax = st.get("pax_per_year_m", 12)
		var r = clamp(pax / 11.0, 5, 16)

		var color = Color(0.4, 0.45, 0.5)
		var tier = st.get("depot_tier", "medium")
		if tier == "major":
			color = Color(0.12, 0.3, 0.85)
		elif tier == "large":
			color = Color(0.15, 0.55, 0.25)
		elif tier == "medium":
			color = Color(0.7, 0.45, 0.1)

		var station = MeshInstance3D.new()
		station.mesh = CylinderMesh.new()
		station.mesh.top_radius = r
		station.mesh.bottom_radius = r * 0.75
		station.mesh.height = 9
		var stat_mat = StandardMaterial3D.new()
		stat_mat.albedo_color = color
		station.material_override = stat_mat
		station.position = pos
		map.add_child(station)

		# Top cap
		var cap = MeshInstance3D.new()
		cap.mesh = CylinderMesh.new()
		cap.mesh.top_radius = r * 0.5
		cap.mesh.bottom_radius = r * 0.5
		cap.mesh.height = 2
		var cap_mat = StandardMaterial3D.new()
		cap_mat.albedo_color = Color(0.95, 0.95, 0.95)
		cap.material_override = cap_mat
		cap.position = pos + Vector3(0, 5.5, 0)
		map.add_child(cap)

		# Label3D
		var label = Label3D.new()
		label.text = "%s\n%dM" % [st.get("name", key).replace("_", " "), int(pax)]
		label.position = pos + Vector3(0, 14, 0)
		label.font_size = 18
		label.modulate = Color(0.9, 0.95, 0.85)
		label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		map.add_child(label)

	# Simple 3D props (trees as cones approx via cylinders)
	for i in range(10):
		var tx = randf_range(-350, 350)
		var tz = randf_range(-120, 120)
		var tree = MeshInstance3D.new()
		tree.mesh = CylinderMesh.new()
		tree.mesh.top_radius = 0
		tree.mesh.bottom_radius = 5
		tree.mesh.height = 12
		var tmat = StandardMaterial3D.new()
		tmat.albedo_color = Color(0.1, 0.35, 0.12)
		tree.material_override = tmat
		tree.position = Vector3(tx, 6, tz)
		map.add_child(tree)

	_add_trains_3d()
	print("Drew 3D Leoland map with ", route_order.size(), " stations")

func _add_trains_3d():
	for t in range(5):
		var train = MeshInstance3D.new()
		train.mesh = BoxMesh.new()
		train.mesh.size = Vector3(10, 3, 5)
		var tmat = StandardMaterial3D.new()
		tmat.albedo_color = Color(1, 0.85, 0.2)
		train.material_override = tmat
		map.add_child(train)
		train.set_meta("train_id", t)
		train.set_meta("speed", 0.18 + randf() * 0.08)

func _update_trains_3d():
	for child in map.get_children():
		if child.has_meta("train_id"):
			var t = child.get_meta("train_id")
			var speed = child.get_meta("speed")
			var prog = fmod(train_progress * speed + t * 0.22, 1.0)
			var idx = int(prog * (rail_points_3d.size() - 1))
			var frac = fmod(prog * (rail_points_3d.size() - 1), 1.0)

			if idx < rail_points_3d.size() - 1:
				var p1 = rail_points_3d[idx]
				var p2 = rail_points_3d[idx + 1]
				var pos = p1.lerp(p2, frac)
				child.position = pos + Vector3(0, 1, 0)
				# face direction
				var dir = (p2 - p1).normalized()
				if dir.length() > 0.01:
					child.look_at(pos + dir + Vector3(0,1,0), Vector3.UP)
