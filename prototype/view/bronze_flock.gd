class_name BronzeFlock
extends Node3D
## One Stymphalian unit drawn as a small flock of Ares' bronze birds (18 第 3 章, 28-art-backlog
## 0.7.2): four of them in a wedge over their cell, each beating its wings on its own count.
## One drops out of the sky for every quarter of the unit's health it loses. Brought down by a
## cymbal, the ones left stand huddled together on the ground; striking, they dive.
##
## The sheet (art/tools/bake_bronze_flock.py) is 5 x 2 cells: wings up, level, down, the dive,
## standing. The top row flies toward the right, the bottom row away toward the left.

const SHEET := preload("res://art/pixel/stymphalian_bird/flock.png")
const FLAP := [0, 1, 2, 1]
const FLAP_FPS := 9.0
## Places in the wedge, leader first, as (ahead, to the side) in cells.
const WEDGE := [Vector2(.30, 0.), Vector2(-.04, .27), Vector2(-.04, -.27), Vector2(-.36, .02)]
## Where each stands once on the ground: close together, not in rank.
const HUDDLE := [Vector2(.16, .05), Vector2(-.12, .24), Vector2(.04, -.25), Vector2(-.24, -.04)]
## Height of the flock over its cell while aloft, in world units.
const CRUISE := .95

var unit: PixelUnit
## The unit's health as a fraction; set by the battle each time it redraws the field.
var health := 1.0
var _birds: Array[Sprite3D] = []
var _seeds: Array[float] = []
var _shown := 4
var _dive := 0.0


func _init(owner_unit: PixelUnit, start_health: float) -> void:
	unit = owner_unit
	health = start_health
	name = "BronzeFlock"
	for i in 4:
		var bird := Sprite3D.new()
		bird.texture = SHEET
		bird.hframes = 5
		bird.vframes = 2
		bird.pixel_size = .016
		bird.offset.y = 20.
		bird.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		bird.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		bird.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
		bird.shaded = false
		bird.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(bird)
		_birds.append(bird)
		_seeds.append(float((absi(owner_unit.unit_id.hash()) >> (i*5)) % 97) / 97.)
	_shown = _alive_count()


func _alive_count() -> int:
	return clampi(ceili(health*4. - .001), 1, 4)


## How high the flock flies over its cell, for the unit's ring, bar and plumb line.
func lift(air: float) -> float:
	return CRUISE*air*(1.-.45*_dive)


func _process(dt: float) -> void:
	# The unit's own painted sprite and its hit strips are the old single bird: never shown.
	unit._sprite.hide()
	unit.reaction.hide()
	var air := 1.-unit.grounded_fall
	var time := unit._time
	var attacking := unit._attacking or unit._sprite.frame_coords.x == 2
	_dive = move_toward(_dive, 1. if attacking and air > .5 else 0., dt*6.)
	var target := _alive_count()
	while _shown > target:
		_shown -= 1
		_drop(_birds[_shown])
	var forward := ([Vector3.BACK, Vector3.RIGHT, Vector3.FORWARD, Vector3.LEFT][unit._direction] as Vector3)
	var side := forward.cross(Vector3.UP)
	# Struck, the wedge scatters and closes again.
	var spread := 1. + .55*sin(PI*unit.hit_phase) if unit.hit_phase < 1. else 1.
	var row := unit._shown_side.y
	var flip := not bool(unit._shown_side.x)
	var surface := maxf(0., PixelUnit.WATER_SURFACE - unit.global_position.y)
	for i in _shown:
		var bird := _birds[i]
		var seed := _seeds[i]
		var slot: Vector2 = ((WEDGE[i] as Vector2)*spread*air + (HUDDLE[i] as Vector2)*(1.-air))*MapView.CHAPTER_CELL_PITCH
		var bob := (.07*sin(time*2.6 + seed*TAU) + .03*sin(time*4.1 + seed*9.))*air
		bird.position = forward*slot.x + side*slot.y + Vector3.UP*(surface + lift(air) + bob)
		var col: int
		if air < .5:
			col = 4
		elif _dive > .5:
			col = 3
		else:
			col = FLAP[int(time*FLAP_FPS + seed*4.) % FLAP.size()]
		bird.frame_coords = Vector2i(col, row)
		bird.flip_h = flip


## A bird killed out of the flock tumbles to the ground under it and is gone.
func _drop(bird: Sprite3D) -> void:
	bird.frame_coords.x = 2
	var fall := create_tween()
	var floor_y := maxf(0., PixelUnit.WATER_SURFACE - unit.global_position.y)
	fall.tween_property(bird, "position:y", floor_y, .55).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	fall.parallel().tween_property(bird, "position:x", bird.position.x + .18, .55)
	fall.tween_property(bird, "scale", Vector3(1., .05, 1.), .18)
	fall.tween_callback(bird.hide)


## The last of the flock killed: every bird still flying falls.
func drop_all() -> void:
	while _shown > 0:
		_shown -= 1
		_drop(_birds[_shown])
		await get_tree().create_timer(.07).timeout
	await get_tree().create_timer(.75).timeout
