extends SceneTree
# Runs the game's main scene, and saves a picture of it each time Apollo asks. It is passed to
# Godot from outside the project, so nothing is added to the game.

var _request := OS.get_environment("APOLLO_SHOT_REQUEST")


func _initialize() -> void:
	var scene := str(ProjectSettings.get_setting("application/run/main_scene", ""))
	if scene.is_empty():
		printerr("ERROR: The game has no main scene (Project Settings > Application > Run).")
		quit(1)
		return
	change_scene_to_file(scene)


func _process(_delta: float) -> bool:
	# The request holds where to save. It is removed first, so each one is answered once.
	if FileAccess.file_exists(_request):
		var target := FileAccess.get_file_as_string(_request).strip_edges()
		DirAccess.remove_absolute(_request)
		root.get_texture().get_image().save_png(target)
	return false
