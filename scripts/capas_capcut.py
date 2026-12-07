#!/usr/bin/env python3
"""Agrega capas a una COPIA de un borrador de CapCut a partir de un plan en JSON.

El usuario corta el video en CapCut. Esta herramienta copia ese borrador con otro nombre y,
sobre la copia, agrega textos, tarjetas de B-roll (con fundidos), efectos de sonido, música, flashes, zooms y un
ajuste de color por clip; también recorta, cambia la velocidad (global o por clip) y quita textos de relleno.
Cada elemento queda como un elemento normal de CapCut, en una pista con nombre, para corregirlo
a mano. El borrador original nunca se escribe.

Uso:
  python3 capas_capcut.py --origen "1202" --info
  python3 capas_capcut.py --origen "1202" --linea "Línea de tiempo 01" --plan plan.json \\
      --nombre "1202 capas" [--probar CARPETA]

Sin --probar hay que cerrar CapCut antes. Con --probar CARPETA la copia se escribe completa en
CARPETA y no se toca la carpeta de borradores de CapCut. El esquema del plan está en references/herramientas.md.
"""
import argparse
import copy
import hashlib
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import time
import unicodedata
import uuid
import zlib
from collections import Counter
from fractions import Fraction
from pathlib import Path

DATOS_CAPCUT = Path.home() / "Movies/CapCut/User Data"
DRAFTS = DATOS_CAPCUT / "Projects/com.lveditor.draft"
FUENTE_SISTEMA = "/Applications/CapCut.app/Contents/Resources/Font/SystemFont/en.ttf"
ARCHIVOS_JSON = ("draft_info.json", "draft_info.json.bak", "template-2.tmp")
ANEXOS = ("attachment_editing.json", "attachment_pc_common.json", "draft.extra")
MARCA = ".generado_capas"  # deja constancia de que la copia la creó esta herramienta
CARPETA_MEDIOS = "assets/capas"  # dentro de la copia; ahí quedan los medios del plan
FORMATOS_PROBADOS = ("196.0.0", "197.0.0")  # CapCut 9.9.5 y 10.0.0-beta3
IMAGENES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".heic", ".tif", ".tiff"}
DURACION_FOTO = 10_800_000_000  # la duración que CapCut le da al material de una imagen
PRIMER_INDICE_TEXTO = 14000  # CapCut numera el orden de dibujo de los textos desde aquí
CUADROS_TOLERANCIA_CORTE = 2  # un flash usa la transición si hay un corte así de cerca

# Formas de JSON copiadas de borradores hechos por CapCut en esta máquina (ver «_origen»).
# No se escriben a mano: así cada elemento nuevo tiene los mismos campos que uno hecho en CapCut.
PLANTILLAS = json.loads(r'''{
"_origen":{"video":"1202 (CapCut 10.0.0-beta3)","texto":"1125 (CapCut 9.9.5-beta1)","audio":"1125 (CapCut 9.9.5-beta1)","fundido_audio":"1122 (1) (CapCut 9.9.5-beta1)","transicion":"1122 (1) (CapCut 9.9.5-beta1)","fotograma_clave":"1125 (CapCut 9.9.5-beta1)","efecto_brillo":"1125 y 1126 (1) (CapCut 9.9.5-beta1)","efecto_fuego":"1125 (CapCut 9.9.5-beta1)","ajuste_color":".recycle_bin/1122 LOOK 00 Base equilibrada (formato 195.0.0, CapCut 9.9.0-beta5; generar_looks.py solo cambió valores de un ajuste hecho en CapCut)"},
"pista":{"id":"","type":"video","flag":0,"attribute":0,"name":"","is_default_name":true,"track_color_tag":"","segments":[]},
"extras_video":[["speeds",{"id":"","type":"speed","mode":0,"speed":1.0,"curve_speed":null}],["placeholder_infos",{"id":"","type":"placeholder_info","meta_type":"none","res_path":"","res_text":"","error_path":"","error_text":""}],["canvases",{"id":"","type":"canvas_color","color":"","blur":0.0,"image":"","album_image":"","image_id":"","image_name":"","source_platform":0,"team_id":""}],["sound_channel_mappings",{"id":"","type":"","audio_channel_mapping":0,"is_config_open":false}],["material_colors",{"id":"","is_color_clip":false,"is_gradient":false,"solid_color":"","gradient_colors":[],"gradient_percents":[],"gradient_angle":90.0,"width":0.0,"height":0.0}],["vocal_separations",{"id":"","type":"vocal_separation","choice":0,"removed_sounds":[],"time_range":null,"production_path":"","final_algorithm":"","enter_from":""}]],
"seg_video":{"id":"","source_timerange":{"start":0,"duration":0},"target_timerange":{"start":0,"duration":0},"render_timerange":{"start":0,"duration":0},"desc":"","state":0,"speed":1.0,"is_loop":false,"is_tone_modify":false,"reverse":false,"intensifies_audio":false,"cartoon":false,"volume":1.0,"last_nonzero_volume":1.0,"clip":{"scale":{"x":1.0,"y":1.0},"rotation":0.0,"rotation3d":[],"transform":{"x":0.0,"y":0.0},"flip":{"vertical":false,"horizontal":false},"alpha":1.0},"uniform_scale":{"on":true,"value":1.0},"material_id":"","extra_material_refs":[],"render_index":0,"keyframe_refs":[],"enable_lut":true,"enable_adjust":true,"enable_hsl":false,"visible":true,"group_id":"","enable_color_curves":true,"enable_hsl_curves":true,"track_render_index":0,"hdr_settings":{"mode":1,"intensity":1.0,"nits":1000},"hdr_vivid_settings":null,"enable_color_wheels":true,"track_attribute":0,"is_placeholder":false,"template_id":"","enable_smart_color_adjust":false,"template_scene":"default","common_keyframes":[],"caption_info":null,"responsive_layout":{"enable":false,"target_follow":"","size_layout":0,"horizontal_pos_layout":0,"vertical_pos_layout":0},"enable_color_match_adjust":false,"enable_color_correct_adjust":false,"enable_adjust_mask":false,"raw_segment_id":"","lyric_keyframes":null,"enable_video_mask":true,"digital_human_template_group_id":"","color_correct_alg_result":"","source":"segmentsourcenormal","enable_mask_stroke":false,"enable_mask_shadow":false,"enable_color_adjust_pro":false,"segment_color_tag":"","lumi_occlusion":null},
"mat_video":{"id":"","unique_id":"","type":"video","duration":0,"path":"","media_path":"","local_id":"","has_audio":false,"reverse_path":"","intensifies_path":"","reverse_intensifies_path":"","intensifies_audio_path":"","cartoon_path":"","width":0,"height":0,"category_id":"","category_name":"local","material_id":"","material_name":"","material_url":"","crop":{"upper_left_x":0.0,"upper_left_y":0.0,"upper_right_x":1.0,"upper_right_y":0.0,"lower_left_x":0.0,"lower_left_y":1.0,"lower_right_x":1.0,"lower_right_y":1.0},"crop_ratio":"free","audio_fade":null,"crop_scale":1.0,"extra_type_option":0,"stable":{"stable_level":0,"matrix_path":"","time_range":{"start":0,"duration":0}},"matting":{"flag":0,"path":"","interactiveTime":[],"has_use_quick_brush":false,"strokes":[],"has_use_quick_eraser":false,"expansion":0,"feather":0,"reverse":false,"custom_matting_id":"","enable_matting_stroke":false,"is_clould":false,"mask_video_path":"","cloud_product_fps":0.0,"usage":""},"source":0,"source_platform":0,"formula_id":"","check_flag":62978047,"video_algorithm":{"algorithms":[],"time_range":null,"path":"","gameplay_configs":[],"ai_in_painting_config":[],"complement_frame_config":null,"motion_blur_config":null,"deflicker":null,"noise_reduction":null,"quality_enhance":null,"super_resolution":null,"ai_background_configs":[],"smart_complement_frame":null,"aigc_generate":null,"aigc_generate_list":[],"mouth_shape_driver":null,"ai_expression_driven":null,"ai_motion_driven":null,"image_interpretation":null,"story_video_modify_video_config":{"task_id":"","is_overwrite_last_video":false,"tracker_task_id":"","generate_id":"","generate_card_id":""},"skip_algorithm_index":[]},"is_unified_beauty_mode":false,"is_set_beauty_mode":false,"object_locked":null,"smart_motion":null,"multi_camera_info":null,"freeze":null,"picture_from":"none","picture_set_category_id":"","picture_set_category_name":"","team_id":"","local_material_id":"","origin_material_id":"","request_id":"","has_sound_separated":false,"is_text_edit_overdub":false,"is_ai_generate_content":false,"is_video_copilot_aigc_content":false,"aigc_type":"none","is_copyright":false,"aigc_history_id":"","aigc_item_id":"","local_material_from":"","smart_match_info":null,"beauty_face_preset_infos":[],"beauty_body_preset_id":"","beauty_face_auto_preset":{"preset_id":"","name":"","rate_map":"","scene":""},"beauty_face_auto_preset_infos":[],"beauty_body_auto_preset":null,"live_photo_timestamp":-1,"live_photo_cover_path":"","content_feature_info":null,"corner_pin":null,"surface_trackings":[],"video_mask_stroke":{"resource_id":"","path":"","type":"","color":"","size":0.0,"alpha":0.0,"distance":0.0,"texture":0.0,"horizontal_shift":0.0,"vertical_shift":0.0},"video_mask_shadow":{"resource_id":"","path":"","color":"","alpha":0.0,"blur":0.0,"distance":0.0,"angle":0.0},"pre_applied_vip_materials":[],"workflow_node_id":""},
"anim_vacia":{"id":"","type":"sticker_animation","animations":[],"multi_language_current":"none"},
"seg_texto":{"id":"","source_timerange":null,"target_timerange":{"start":0,"duration":0},"render_timerange":{"start":0,"duration":0},"desc":"","state":0,"speed":1.0,"is_loop":false,"is_tone_modify":false,"reverse":false,"intensifies_audio":false,"cartoon":false,"volume":1.0,"last_nonzero_volume":1.0,"clip":{"scale":{"x":1.0,"y":1.0},"rotation":0.0,"rotation3d":[],"transform":{"x":0.0,"y":0.0},"flip":{"vertical":false,"horizontal":false},"alpha":1.0},"uniform_scale":{"on":true,"value":1.0},"material_id":"","extra_material_refs":[],"render_index":14001,"keyframe_refs":[],"enable_lut":false,"enable_adjust":false,"enable_hsl":false,"visible":true,"group_id":"","enable_color_curves":true,"enable_hsl_curves":true,"track_render_index":1,"hdr_settings":null,"hdr_vivid_settings":null,"enable_color_wheels":true,"track_attribute":0,"is_placeholder":false,"template_id":"","enable_smart_color_adjust":false,"template_scene":"default","common_keyframes":[],"caption_info":null,"responsive_layout":{"enable":false,"target_follow":"","size_layout":0,"horizontal_pos_layout":0,"vertical_pos_layout":0},"enable_color_match_adjust":false,"enable_color_correct_adjust":false,"enable_adjust_mask":false,"raw_segment_id":"","lyric_keyframes":null,"enable_video_mask":true,"digital_human_template_group_id":"","color_correct_alg_result":"","source":"segmentsourcenormal","enable_mask_stroke":false,"enable_mask_shadow":false,"enable_color_adjust_pro":false,"segment_color_tag":"","lumi_occlusion":null},
"mat_texto":{"recognize_task_id":"","id":"","name":"","recognize_text":"","recognize_model":"","punc_model":"","type":"text","content":"","base_content":"","words":{"start_time":[],"end_time":[],"text":[]},"current_words":{"start_time":[],"end_time":[],"text":[]},"global_alpha":1.0,"combo_info":{"text_templates":[]},"caption_template_info":{"resource_id":"","third_resource_id":"","resource_name":"","category_id":"","category_name":"","effect_id":"","request_id":"","path":"","is_new":false,"source_platform":0},"layer_weight":1,"letter_spacing":0.0,"text_curve":null,"text_loop_on_path":false,"offset_on_path":0.0,"enable_path_typesetting":false,"text_exceeds_path_process_type":0,"text_typesetting_paths":null,"text_typesetting_paths_file":"","text_typesetting_path_index":0,"line_spacing":0.02,"has_shadow":false,"shadow_color":"","shadow_alpha":0.9,"shadow_smoothing":0.45,"shadow_distance":5.0,"shadow_point":{"x":0.6363961030678928,"y":-0.6363961030678927},"shadow_angle":-45.0,"shadow_thickness_projection_enable":false,"shadow_thickness_projection_angle":0.0,"shadow_thickness_projection_distance":0.0,"border_alpha":1.0,"border_color":"","border_width":0.08,"border_mode":0,"style_name":"","text_color":"#FFFFFF","text_alpha":1.0,"font_name":"","font_title":"none","font_size":15.0,"font_path":"/Applications/CapCut.app/Contents/Resources/Font/SystemFont/en.ttf","font_id":"","font_resource_id":"","initial_scale":1.0,"font_url":"","typesetting":0,"alignment":1,"line_feed":1,"use_effect_default_color":true,"is_rich_text":false,"shape_clip_x":false,"shape_clip_y":false,"ktv_color":"","text_to_audio_ids":[],"bold_width":0.0,"italic_degree":0,"underline":false,"underline_width":0.05,"underline_offset":0.22,"sub_type":0,"check_flag":7,"text_size":30,"font_category_name":"","font_source_platform":0,"font_third_resource_id":"","font_category_id":"","add_type":0,"operation_type":0,"recognize_type":0,"fonts":[],"background_color":"","background_alpha":1.0,"background_style":0,"background_round_radius":0.0,"background_width":0.14,"background_height":0.14,"background_vertical_offset":0.0,"background_horizontal_offset":0.0,"background_fill":"","single_char_bg_enable":false,"single_char_bg_color":"","single_char_bg_alpha":1.0,"single_char_bg_round_radius":0.3,"single_char_bg_width":0.0,"single_char_bg_height":0.0,"single_char_bg_vertical_offset":0.0,"single_char_bg_horizontal_offset":0.0,"font_team_id":"","tts_auto_update":false,"text_preset_resource_id":"","group_id":"","preset_id":"","preset_name":"","preset_category":"","preset_category_id":"","preset_index":0,"preset_has_set_alignment":false,"force_apply_line_max_width":false,"language":"","relevance_segment":[],"original_size":[],"fixed_width":-1.0,"fixed_height":-1.0,"autoAdaptCanvasEnabled":false,"line_max_width":0.82,"oneline_cutoff":false,"cutoff_postfix":"","subtitle_template_original_fontsize":0.0,"subtitle_keywords":null,"inner_padding":-1.0,"multi_language_current":"none","source_from":"","is_lyric_effect":false,"lyric_group_id":"","lyrics_template":{"resource_id":"","resource_name":"","panel":"","effect_id":"","path":"","category_id":"","category_name":"","request_id":""},"is_batch_replace":false,"is_words_linear":false,"ssml_content":"","subtitle_keywords_config":null,"sub_template_id":-1,"translate_original_text":"","adjust_params":[]},
"entradas":{"Acercamiento":{"id":"7646373277132180757","type":"in","start":0,"duration":500000,"path":"Cache/effect/7646373277132180757/1ce31feb11e05de4224c365979717809","platform":"all","resource_id":"7646373277132180757","third_resource_id":"0","source_platform":1,"name":"Acercamiento","category_id":"ruchang","category_name":"Entrada","panel":"","material_type":"sticker","anim_adjust_params":null,"request_id":""},"Aparición progresiva":{"id":"6724916044072227332","type":"in","start":0,"duration":300000,"path":"Cache/effect/6724916044072227332/3ed092e2c06abae5644f5f12014e3020","platform":"all","resource_id":"6724916044072227332","third_resource_id":"6724916044072227332","source_platform":1,"name":"Aparición progresiva","category_id":"ruchang","category_name":"text","panel":"","material_type":"sticker","anim_adjust_params":null,"request_id":""},"Aparición hacia abajo":{"id":"7149113292747706881","type":"in","start":0,"duration":300000,"path":"Cache/effect/7149113292747706881/a7b05a11c6bdc7010cc4dc7f1d276407","platform":"all","resource_id":"7149113292747706881","third_resource_id":"7149113292747706881","source_platform":1,"name":"Aparición hacia abajo","category_id":"ruchang","category_name":"text","panel":"","material_type":"sticker","anim_adjust_params":null,"request_id":""},"Deslizamiento hacia arriba":{"id":"7646376230287052040","type":"in","start":0,"duration":300000,"path":"Cache/effect/7646376230287052040/2f2d8b3de4f7358a76238c2215bd661e","platform":"all","resource_id":"7646376230287052040","third_resource_id":"0","source_platform":1,"name":"Deslizamiento hacia arriba","category_id":"ruchang","category_name":"text","panel":"","material_type":"sticker","anim_adjust_params":null,"request_id":""},"Deslizar hacia la derecha":{"id":"6724920136056181256","type":"in","start":0,"duration":300000,"path":"Cache/effect/6724920136056181256/c49f75ef6e0f886e570f68a00f7c1312","platform":"all","resource_id":"6724920136056181256","third_resource_id":"6724920136056181256","source_platform":1,"name":"Deslizar hacia la derecha","category_id":"ruchang","category_name":"text","panel":"","material_type":"sticker","anim_adjust_params":null,"request_id":""}},
"extras_audio":[["speeds",{"id":"","type":"speed","mode":0,"speed":1.0,"curve_speed":null}],["placeholder_infos",{"id":"","type":"placeholder_info","meta_type":"none","res_path":"","res_text":"","error_path":"","error_text":""}],["beats",{"id":"","type":"beats","enable_ai_beats":false,"gear":404,"gear_count":0,"mode":404,"user_beats":[],"user_delete_ai_beats":null,"ai_beats":{"melody_url":"","melody_path":"","beats_url":"","beats_path":"","melody_percents":[0.0],"beat_speed_infos":[]}}],["sound_channel_mappings",{"id":"","type":"none","audio_channel_mapping":0,"is_config_open":false}],["vocal_separations",{"id":"","type":"vocal_separation","choice":0,"removed_sounds":[],"time_range":null,"production_path":"","final_algorithm":"","enter_from":""}]],
"seg_audio":{"id":"","source_timerange":{"start":0,"duration":0},"target_timerange":{"start":0,"duration":0},"render_timerange":{"start":0,"duration":0},"desc":"","state":0,"speed":1.0,"is_loop":false,"is_tone_modify":false,"reverse":false,"intensifies_audio":false,"cartoon":false,"volume":1.0,"last_nonzero_volume":1.0,"clip":null,"uniform_scale":null,"material_id":"","extra_material_refs":[],"render_index":0,"keyframe_refs":[],"enable_lut":false,"enable_adjust":false,"enable_hsl":false,"visible":true,"group_id":"","enable_color_curves":true,"enable_hsl_curves":true,"track_render_index":0,"hdr_settings":null,"hdr_vivid_settings":null,"enable_color_wheels":true,"track_attribute":0,"is_placeholder":false,"template_id":"","enable_smart_color_adjust":false,"template_scene":"default","common_keyframes":[],"caption_info":null,"responsive_layout":{"enable":false,"target_follow":"","size_layout":0,"horizontal_pos_layout":0,"vertical_pos_layout":0},"enable_color_match_adjust":false,"enable_color_correct_adjust":false,"enable_adjust_mask":false,"raw_segment_id":"","lyric_keyframes":null,"enable_video_mask":true,"digital_human_template_group_id":"","color_correct_alg_result":"","source":"segmentsourcenormal","enable_mask_stroke":false,"enable_mask_shadow":false,"enable_color_adjust_pro":false,"segment_color_tag":"","lumi_occlusion":null},
"mat_audio":{"id":"","unique_id":"","type":"extract_music","name":"","duration":0,"path":"","category_name":"local","wave_points":[],"music_id":"","app_id":0,"text_id":"","tone_type":"","source_platform":0,"video_id":"","effect_id":"","resource_id":"","third_resource_id":"","category_id":"","intensifies_path":"","formula_id":"","check_flag":1,"team_id":"","local_material_id":"","tone_speaker":"","mock_tone_speaker":"","tone_effect_id":"","tone_effect_name":"","tone_platform":"","cloned_model_type":"","tone_category_id":"","tone_category_name":"","tone_second_category_id":"","tone_second_category_name":"","tone_emotion_name_key":"","tone_emotion_style":"","tone_emotion_role":"","tone_emotion_selection":"","tone_emotion_scale":0.0,"moyin_emotion":"","request_id":"","query":"","search_id":"","sound_separate_type":"","is_text_edit_overdub":false,"is_ugc":false,"is_ai_clone_tone":false,"is_ai_clone_tone_post":false,"source_from":"","copyright_limit_type":"none","aigc_history_id":"","aigc_item_id":"","music_source":"","pgc_id":"","pgc_name":"","similiar_music_info":{"original_song_id":"","original_song_name":""},"ai_music_type":0,"ai_music_enter_from":"","lyric_type":0,"tts_task_id":"","tts_generate_scene":"","ai_music_generate_scene":0,"tts_benefit_info":{"benefit_type":"none","benefit_log_id":"","benefit_log_extra":"","benefit_amount":-1},"tts_language_info":null,"is_ai_generate_content":false,"aigc_audio_type":"none","aigc_audio_generate_info":null},
"fotograma_clave":{"grupo":{"id":"","material_id":"","property_type":"KFTypeScaleX","keyframe_list":[]},"punto":{"id":"","curveType":"Line","time_offset":0,"left_control":{"x":0.0,"y":0.0},"right_control":{"x":0.0,"y":0.0},"values":[0.0],"string_value":"","graphID":""}},
"fundido_audio":{"id":"","type":"audio_fade","fade_type":0,"fade_in_duration":0,"fade_out_duration":0},
"transicion_flash":{"id":"","type":"transition","name":"Flash blanco","effect_id":"6724845376098013708","resource_id":"6724845376098013708","third_resource_id":"6724845376098013708","source_platform":1,"sub_type":0,"adjust_params":[],"path":"Cache/effect/6724845376098013708/b033ea56618d5b0f098071fb326bb02a","duration":66666,"is_overlap":false,"platform":"all","category_id":"2037709432","category_name":"Clásica","request_id":"","is_ai_transition":false,"video_path":"","task_id":""},
"ajuste_color":{"tipos":[["brightness","v2"],["contrast","v3"],["saturation","v1"],["sharpen","v1"],["highlight","v3"],["shadow","v3"],["white",""],["black",""],["clear",""],["temperature","v3"],["tone","v3"],["fade",""],["light_sensation",""],["vignetting","v1"],["lut","",{"path":"","value":1.0}],["smart_color_adjust","",{"name":"color-adjustment","value":0.6208314598321343}]],"efecto":{"id":"","effect_id":"7501974767453474064","resource_id":"7501974767453474064","third_resource_id":"","name":"","report_name":"","type":"","sub_type":"none","path":"Cache/effect/7501974767453474064/26e574bcfa176c3c1a1f7fd5df0a4996","value":0.0,"visible":true,"item_effect_type":0,"category_id":"","category_name":"","category_key":"","sub_category_id":"","sub_category_name":"","platform":"all","apply_target_type":0,"source_platform":1,"version":"","adjust_params":[],"time_range":null,"formula_id":"","enable_skin_tone_correction":false,"algorithm_artifact_path":"","intensity_key":"","face_adjust_params":[],"exclusion_group":[],"panel_id":"","bloom_params":null,"request_id":"","color_match_info":{"target_feature_path":"","source_feature_path":"","target_image_path":"","reference_id":"","reference_name":"","custom_reference_id":"","custom_target_image_path":"","custom_target_feature_path":""},"multi_language_current":"","lumi_hub_path":"Cache/effect/7501974767453474064/26e574bcfa176c3c1a1f7fd5df0a4996/lumi_hub_path","covering_relation_change":0,"beauty_face_auto_preset_id":"","beauty_body_auto_preset_id":"","beauty_face_auto_retouch_info":{"face_id":[],"beauty_face_auto_retouch_id":""},"smart_color_mode":0,"is_from_intelligent_quality":false,"transparent_params":"","is_aigc_filter":false,"aigc_current_artifact_path":""}},
"efectos_texto":{"DeepGlow":{"id":"","effect_id":"7367637998579487248","resource_id":"7367637998579487248","third_resource_id":"","name":"DeepGlow","report_name":"","type":"bloom","sub_type":"none","path":"Cache/effect/7367637998579487248/9c7e9af83b4e4effc689afcd35febcd5","value":0.0,"visible":true,"item_effect_type":0,"category_id":"","category_name":"","category_key":"","sub_category_id":"","sub_category_name":"","platform":"all","apply_target_type":0,"source_platform":1,"version":"","adjust_params":[],"time_range":null,"formula_id":"","enable_skin_tone_correction":false,"algorithm_artifact_path":"","intensity_key":"","face_adjust_params":[],"exclusion_group":[],"panel_id":"text_glow","bloom_params":{"color":"#ff0000","strength":0.3684014892578125,"range":0.44999998807907104,"dir_x":0.0,"dir_y":0.0},"request_id":"","color_match_info":null,"multi_language_current":"","lumi_hub_path":"","covering_relation_change":0,"beauty_face_auto_preset_id":"","beauty_body_auto_preset_id":"","beauty_face_auto_retouch_info":{"face_id":[],"beauty_face_auto_retouch_id":""},"smart_color_mode":0,"is_from_intelligent_quality":false,"transparent_params":"","is_aigc_filter":false,"aigc_current_artifact_path":""},"neón brillante":{"id":"","effect_id":"7194814295517958657","resource_id":"7194814295517958657","third_resource_id":"","name":"neón brillante","report_name":"","type":"bloom","sub_type":"none","path":"Cache/effect/7194814295517958657/b1985a36a9c9ecd0395004fb85ab9097","value":0.0,"visible":true,"item_effect_type":0,"category_id":"","category_name":"","category_key":"","sub_category_id":"","sub_category_name":"","platform":"all","apply_target_type":0,"source_platform":1,"version":"","adjust_params":[],"time_range":null,"formula_id":"","enable_skin_tone_correction":false,"algorithm_artifact_path":"","intensity_key":"","face_adjust_params":[],"exclusion_group":[],"panel_id":"text_glow","bloom_params":{"color":"#f4c70f","strength":0.5351216603053435,"range":0.4,"dir_x":0.5,"dir_y":0.5},"request_id":"","color_match_info":null,"multi_language_current":"","lumi_hub_path":"","covering_relation_change":0,"beauty_face_auto_preset_id":"","beauty_body_auto_preset_id":"","beauty_face_auto_retouch_info":{"face_id":[],"beauty_face_auto_retouch_id":""},"smart_color_mode":0,"is_from_intelligent_quality":false,"transparent_params":"","is_aigc_filter":false,"aigc_current_artifact_path":""},"ART EN ANIMATED FIRE BURNING EFFECT":{"id":"","effect_id":"7647541377374473473","resource_id":"7647541377374473473","third_resource_id":"0","name":"ART EN ANIMATED FIRE BURNING EFFECT","report_name":"","type":"text_effect","sub_type":"none","path":"Cache/effect/7647541377374473473/7a6c01a4b1cd7995037adc0a49a2c948","value":1.0,"visible":true,"item_effect_type":0,"category_id":"2037710598","category_name":"Animación","category_key":"","sub_category_id":"","sub_category_name":"","platform":"all","apply_target_type":0,"source_platform":1,"version":"","adjust_params":[],"time_range":null,"formula_id":"","enable_skin_tone_correction":false,"algorithm_artifact_path":"","intensity_key":"","face_adjust_params":[],"exclusion_group":[],"panel_id":"","bloom_params":null,"request_id":"","color_match_info":{"target_feature_path":"","source_feature_path":"","target_image_path":"","reference_id":"","reference_name":"","custom_reference_id":"","custom_target_image_path":"","custom_target_feature_path":""},"multi_language_current":"","lumi_hub_path":"","covering_relation_change":0,"beauty_face_auto_preset_id":"","beauty_body_auto_preset_id":"","beauty_face_auto_retouch_info":{"face_id":[],"beauty_face_auto_retouch_id":""},"smart_color_mode":0,"is_from_intelligent_quality":false,"transparent_params":"","is_aigc_filter":false,"aigc_current_artifact_path":""}}
}''')

ALIAS_ENTRADA = {"fundido": "Aparición progresiva", "fade": "Aparición progresiva", "zoom": "Acercamiento"}
ALIAS_EFECTO = {"glow": "DeepGlow", "brillo": "DeepGlow", "neon": "neón brillante", "led": "neón brillante",
                "fuego": "ART EN ANIMATED FIRE BURNING EFFECT"}
VOLUMEN_MAXIMO = 10.0  # el tope de CapCut (+20 dB)
VELOCIDAD_MINIMA, VELOCIDAD_MAXIMA = 0.5, 3.0
ALINEACIONES = {"izquierda": 0, "centro": 1, "derecha": 2}
TRANSFERENCIA_HLG = "arib-std-b67"  # video HDR HLG de iPhone: la compensación medida en SDR no le sirve
PISTAS_COLOR = ("principal", "broll")
PARAMETROS_LOOK = ("brightness", "contrast", "saturation", "highlight", "shadow", "white", "black", "sharpen",
                   "light_sensation", "temperature", "tone", "fade", "vignetting")

CLAVES = {
    "plan": {"principal", "textos", "capas", "sonidos", "musica", "flashes", "zooms", "color", "quitar_textos", "nota"},
    "principal": {"desde", "hasta", "velocidad", "velocidades", "volumen", "tramos", "nota"},
    "color": {"look", "compensar", "pistas", "nota"},
    "look": set(PARAMETROS_LOOK),
    "tramo_principal": {"desde", "hasta", "volumen", "nota"},
    "texto": {"desde", "hasta", "texto", "pista", "tamano", "escala", "x", "y", "rotacion", "color", "negrita",
              "cursiva", "subrayado", "fuente", "alineacion", "ancho_max", "caja", "contorno", "sombra", "entrada",
              "efecto", "resaltar", "nota"},
    "efecto": {"nombre", "color", "intensidad", "rango"},
    "caja": {"color", "alfa", "radio", "ancho", "alto"},
    "contorno": {"color", "ancho"},
    "sombra": {"color", "alfa", "distancia", "angulo", "difuminado"},
    "entrada": {"nombre", "duracion"},
    "resaltar": {"palabra", "desde", "hasta", "color", "tamano", "negrita", "cursiva", "subrayado"},
    "capa": {"archivo", "desde", "hasta", "inicio_fuente", "x", "y", "ajuste", "escala", "escala_hasta", "rotacion",
             "opacidad", "pista", "volumen", "entrada_pop", "fundido_entrada", "fundido_salida", "nota"},
    "entrada_pop": {"duracion", "desde_escala", "rebote"},
    "sonido": {"archivo", "en", "volumen", "pista", "desde_fuente", "duracion", "nota"},
    "musica": {"archivo", "desde_fuente", "volumen", "fundido_entrada", "fundido_salida", "desde", "hasta", "pista",
               "nota"},
    "flash": {"en", "modo", "duracion", "opacidad", "pista", "nota"},
    "zoom": {"desde", "hasta", "escala_desde", "escala_hasta", "nota"},
}


class ErrorCapas(Exception):
    """Un problema que se le explica al usuario; no se escribe nada."""


def nuevo_id():
    return str(uuid.uuid4()).upper()


def sin_acentos(texto):
    plano = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in plano if unicodedata.category(c) != "Mn").strip()


def largo_utf16(texto):
    """CapCut cuenta los rangos de estilo en unidades UTF-16 (un emoji ocupa dos)."""
    return len(texto.encode("utf-16-le")) // 2


def leer_json(ruta):
    crudo = Path(ruta).read_bytes()
    try:
        return json.loads(crudo)
    except ValueError:
        if not crudo.lstrip().startswith(b"{"):
            raise ErrorCapas(f"«{ruta}» está cifrado: CapCut cifra algunos borradores y no se pueden leer.")
        raise ErrorCapas(f"«{ruta}» está incompleto: CapCut puede estar guardando. Vuelve a intentarlo.")


def compacto(dato):
    return json.dumps(dato, ensure_ascii=False, separators=(",", ":"))


def png_liso(ancho, alto, rgb=(255, 255, 255)):
    """Un PNG de un solo color, sin depender de librerías externas."""
    def bloque(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))
    filas = (b"\x00" + bytes(rgb) * ancho) * alto
    return (b"\x89PNG\r\n\x1a\n" + bloque(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0))
            + bloque(b"IDAT", zlib.compress(filas, 9)) + bloque(b"IEND", b""))


def sondear(ruta):
    """Duración (microsegundos), tamaño y si tiene audio, con ffprobe."""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,width,height,color_transfer:stream_side_data=rotation", "-of", "json",
             str(ruta)],
            capture_output=True, text=True)
    except FileNotFoundError:
        raise ErrorCapas("Hace falta ffprobe (viene con ffmpeg) para medir los medios del plan.")
    if r.returncode != 0:
        raise ErrorCapas(f"ffprobe no pudo leer «{ruta}»: {r.stderr.strip()[:200]}")
    datos = json.loads(r.stdout)
    info = {"duracion": 0, "ancho": 0, "alto": 0, "audio": False, "video": False, "transferencia": ""}
    try:
        info["duracion"] = int(float(datos.get("format", {}).get("duration", 0)) * 1_000_000)
    except (TypeError, ValueError):
        pass
    for flujo in datos.get("streams", []):
        if flujo.get("codec_type") == "audio":
            info["audio"] = True
        elif flujo.get("codec_type") == "video" and not info["video"]:
            info["video"] = True
            info["transferencia"] = flujo.get("color_transfer") or ""
            ancho, alto = flujo.get("width", 0), flujo.get("height", 0)
            giro = next((int(float(x["rotation"])) for x in flujo.get("side_data_list", []) if "rotation" in x), 0)
            info["ancho"], info["alto"] = (alto, ancho) if abs(giro) in (90, 270) else (ancho, alto)
    return info


# ---------- compensación de color por clip ----------
# medir() y compensacion() están copiadas, sin cambios de lógica, de un generador de looks de color externo
# (generar_looks.py, fuera de este repositorio). Se copiaron en vez de importarse porque ese archivo corre su
# programa al importarlo.
def acotar(v, lo, hi):
    return max(lo, min(hi, v))


def medir(path, segundo):
    """Estadisticas de un fotograma del material original (sin grade)."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{segundo:.3f}", "-i", path, "-frames:v", "1",
         "-vf", "scale=64:86", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True).stdout
    px = [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw), 3)]
    luma = lambda p: 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]
    orden = sorted(luma(p) for p in px)
    n = len(px)
    claros = [p for p in px if luma(p) >= orden[int(n * 0.75)]]
    r, g, b = (sum(p[i] for p in claros) / len(claros) for i in range(3))
    return dict(p50=orden[n // 2], p95=orden[int(n * 0.95)], rb=r - b, gcast=g - (r + b) / 2)


def compensacion(m, exp_k, ref):
    """Ajustes por corte para igualar exposicion y dominante entre escenas.

    ref = dominante mediana de todos los cortes: cada corte se acerca a ella.
    """
    c = Counter()
    exp = acotar(0.35 * (110 - m["p50"]) / 255, -0.03, 0.10) * exp_k
    c["brightness"] = exp
    if m["p50"] < 70:
        c["shadow"] = 0.12 * exp_k
    if m["p95"] > 180:
        c["highlight"] = -0.15
        c["white"] = -0.25
    c["temperature"] = acotar(-0.015 * (m["rb"] - ref["rb"]), -0.08, 0.08)
    c["tone"] = acotar(0.02 * (m["gcast"] - ref["gcast"]), -0.08, 0.08)
    return c


def valores_de_ajuste(look, compensado=None):
    """Valor final de cada parámetro del ajuste: look + compensación, acotado a −1..1 como en generar_looks.py."""
    compensado = compensado or {}
    return {tipo: round(acotar(look.get(tipo, 0.0) + compensado.get(tipo, 0.0), -1.0, 1.0), 4)
            for tipo, *_ in PLANTILLAS["ajuste_color"]["tipos"] if tipo not in ("lut", "smart_color_adjust")}


# ---------- lectura del plan ----------
def revisar_claves(elemento, tipo, donde, requeridas=()):
    if not isinstance(elemento, dict):
        raise ErrorCapas(f"{donde}: se esperaba un objeto con claves, no {type(elemento).__name__}.")
    sobran = sorted(set(elemento) - CLAVES[tipo])
    if sobran:
        raise ErrorCapas(f"{donde}: clave desconocida {', '.join(sobran)}. "
                         f"Claves válidas: {', '.join(sorted(CLAVES[tipo]))}.")
    faltan = [c for c in requeridas if c not in elemento]
    if faltan:
        raise ErrorCapas(f"{donde}: falta {', '.join(faltan)}.")


def numero(elemento, clave, donde, defecto=None, minimo=None, maximo=None):
    valor = elemento.get(clave, defecto)
    if valor is None:
        return None
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        raise ErrorCapas(f"{donde}: «{clave}» tiene que ser un número.")
    if (minimo is not None and valor < minimo) or (maximo is not None and valor > maximo):
        limites = f"entre {minimo} y {maximo}" if maximo is not None else f"mayor o igual a {minimo}"
        raise ErrorCapas(f"{donde}: «{clave}» vale {valor} y tiene que estar {limites}.")
    return float(valor)


def booleano(elemento, clave, donde, defecto=False):
    valor = elemento.get(clave, defecto)
    if not isinstance(valor, bool):
        raise ErrorCapas(f"{donde}: «{clave}» tiene que ser true o false.")
    return valor


def color_rgb(valor, donde):
    if not isinstance(valor, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", valor):
        raise ErrorCapas(f"{donde}: el color «{valor}» tiene que tener la forma #RRGGBB.")
    return [int(valor[i:i + 2], 16) / 255 for i in (1, 3, 5)]


def nombre_pista(elemento, defecto, donde):
    nombre = elemento.get("pista", defecto)
    if not isinstance(nombre, str) or not nombre.strip():
        raise ErrorCapas(f"{donde}: «pista» tiene que ser un nombre de pista.")
    return nombre.strip()


# ---------- montaje sobre la línea de tiempo ----------
class Montaje:
    """Agrega los elementos del plan a una línea de tiempo (el JSON de draft_info) ya copiada en memoria."""

    def __init__(self, linea, carpeta_medios, carpeta_plan):
        self.d = linea
        self.mats = linea.setdefault("materials", {})
        self.carpeta_medios = Path(carpeta_medios)
        self.carpeta_plan = Path(carpeta_plan)
        self.fps = Fraction(linea.get("fps") or 30).limit_denominator(1001)
        self.total = linea.get("duration", 0)
        if self.total <= 0:
            raise ErrorCapas("La línea de tiempo está vacía: no hay nada sobre lo que agregar capas.")
        lienzo = linea.get("canvas_config") or {}
        self.lienzo = (lienzo.get("width") or 1080, lienzo.get("height") or 1920)
        self.principal = next((t for t in linea["tracks"] if t["type"] == "video" and t["segments"]), None)
        self.indice_principal = linea["tracks"].index(self.principal) if self.principal else None
        self.avisos = []
        self.medios = {}      # archivo de origen -> ruta dentro de la copia
        self.generados = {}   # ruta dentro de la copia -> bytes (medios que crea la herramienta)
        self.tocadas = []     # pistas que recibieron segmentos nuevos
        self.nuevos = set()   # ids de los segmentos agregados
        self.movidos = {}
        self.sondas = {}
        self.conteo = {"transiciones": 0, "zooms": 0, "volumen": 0, "color": 0, "compensados": 0,
                       "textos_quitados": 0}
        self.capas_visuales = []     # (segmento, archivo de origen, nombre de pista pedido) de cada capa
        self.pistas_quitadas = []    # frases para el resumen: pistas propias que quedaron fuera del recorte
        self.cambios_principal = []  # frases para el resumen: recorte y velocidad
        self.origen_principal = {}   # id de clip -> (inicio, fin) en la línea de tiempo original

    # --- tiempo
    def us(self, segundos):
        """Segundos -> microsegundos, ajustados al cuadro como hace CapCut (33333, 66666, 100000…)."""
        cuadro = round(segundos * self.fps)
        return int(cuadro * 1_000_000 * self.fps.denominator // self.fps.numerator)

    def tramo(self, elemento, donde, clave_ini="desde", clave_fin="hasta"):
        ini = self.us(numero(elemento, clave_ini, donde, minimo=0))
        fin = self.us(numero(elemento, clave_fin, donde, minimo=0))
        return self.recortar(ini, fin, donde)

    def recortar(self, ini, fin, donde):
        if ini >= self.total:
            raise ErrorCapas(f"{donde}: empieza en {ini / 1e6:.2f} s y la línea de tiempo dura {self.total / 1e6:.2f} s.")
        if fin > self.total:
            self.avisos.append(f"{donde}: terminaba en {fin / 1e6:.2f} s; se recortó al final de la línea de tiempo "
                               f"({self.total / 1e6:.2f} s).")
            fin = self.total
        if fin - ini < self.us(1 / float(self.fps)):
            raise ErrorCapas(f"{donde}: dura menos de un cuadro (desde {ini / 1e6:.3f} s hasta {fin / 1e6:.3f} s).")
        return ini, fin

    # --- materiales y pistas
    def lista(self, tipo):
        return self.mats.setdefault(tipo, [])

    def clonar_extras(self, plantilla, extra=None, antes_de=None):
        """Los materiales auxiliares que CapCut crea junto a cada segmento (velocidad, lienzo…)."""
        refs = []
        piezas = [list(p) for p in plantilla]
        if extra:
            pos = next((i for i, p in enumerate(piezas) if p[0] == antes_de), len(piezas))
            piezas.insert(pos, list(extra))
        for tipo, material in piezas:
            clon = copy.deepcopy(material)
            clon["id"] = nuevo_id()
            self.lista(tipo).append(clon)
            refs.append(clon["id"])
        return refs

    def pista(self, tipo, nombre, ini, fin, encima=False):
        """La pista con ese nombre donde el tramo no pisa nada; si pisa, prueba «nombre_2», «nombre_3»…
        Con `encima`, además tiene que quedar sobre toda pista de esa familia que tenga algo en el tramo: así
        un clip que entra con fundido se dibuja encima del anterior y el fundido encadenado se ve."""
        def nombre_n(n):
            return nombre if n == 1 else f"{nombre}_{n}"

        def pisa(pista):
            return any(fin > s["target_timerange"]["start"]
                       and ini < s["target_timerange"]["start"] + s["target_timerange"]["duration"]
                       for s in pista["segments"])

        techo = -1  # índice de la pista más alta de la familia que tiene algo en el tramo
        if encima:
            n = 1
            while (existente := next((t for t in self.d["tracks"] if t.get("name") == nombre_n(n)), None)):
                if existente is not self.principal and existente["type"] == tipo and pisa(existente):
                    techo = max(techo, self.d["tracks"].index(existente))
                n += 1
        n = 1
        while True:
            actual = nombre_n(n)
            pista = next((t for t in self.d["tracks"] if t.get("name") == actual), None)
            if pista is not None and pista is not self.principal and pista["type"] == tipo \
                    and self.d["tracks"].index(pista) <= techo:
                n += 1
                continue
            if pista is None:
                pista = copy.deepcopy(PLANTILLAS["pista"])
                pista.update(id=nuevo_id(), type=tipo, name=actual, is_default_name=False,
                             flag=2 if tipo == "video" else 0, segments=[])
                self.d["tracks"].append(pista)
            elif pista is self.principal:
                raise ErrorCapas(f"«{actual}» es la pista principal del corte: ahí no se agregan segmentos.")
            elif pista["type"] != tipo:
                raise ErrorCapas(f"La pista «{actual}» ya existe en el borrador y es de tipo {pista['type']}, no {tipo}.")
            libre = all(fin <= s["target_timerange"]["start"]
                        or ini >= s["target_timerange"]["start"] + s["target_timerange"]["duration"]
                        for s in pista["segments"])
            if libre:
                if n > 1:
                    self.movidos[(nombre, actual)] = self.movidos.get((nombre, actual), 0) + 1
                return pista
            n += 1

    def colocar(self, pista, segmento):
        pista["segments"].append(segmento)
        self.nuevos.add(segmento["id"])
        if pista not in self.tocadas:
            self.tocadas.append(pista)

    def medio(self, archivo, donde):
        """Registra un archivo del plan y devuelve su ruta absoluta dentro de la copia."""
        if not isinstance(archivo, str) or not archivo:
            raise ErrorCapas(f"{donde}: falta la ruta del archivo.")
        origen = Path(archivo).expanduser()
        if not origen.is_absolute():
            origen = self.carpeta_plan / origen
        origen = origen.resolve()
        if not origen.is_file():
            raise ErrorCapas(f"{donde}: no existe el archivo «{origen}».")
        if origen not in self.medios:
            huella = hashlib.sha1(f"{origen}|{origen.stat().st_size}|{origen.stat().st_mtime_ns}".encode()).hexdigest()
            self.medios[origen] = self.carpeta_medios / f"{origen.stem}-{huella[:8]}{origen.suffix.lower()}"
        return origen, self.medios[origen]

    def sonda(self, origen):
        if origen not in self.sondas:
            self.sondas[origen] = sondear(origen)
        return self.sondas[origen]

    def fotogramas_clave(self, propiedad, puntos):
        """Grupo de fotogramas clave lineales. `puntos` = [(microsegundos en el material, valor)]."""
        grupo = copy.deepcopy(PLANTILLAS["fotograma_clave"]["grupo"])
        grupo.update(id=nuevo_id(), property_type=propiedad, keyframe_list=[])
        for momento, valor in sorted(dict(puntos).items()):
            punto = copy.deepcopy(PLANTILLAS["fotograma_clave"]["punto"])
            punto.update(id=nuevo_id(), time_offset=int(momento), values=[float(valor)])
            grupo["keyframe_list"].append(punto)
        return grupo

    # --- textos
    def estilo(self, a, b, base, contorno, sombra, efecto=None):
        estilo = {"fill": {"content": {"solid": {"color": base["rgb"]}, "render_type": "solid"}}, "range": [a, b]}
        if efecto:
            estilo["effectStyle"] = dict(efecto)
        if contorno:
            estilo["strokes"] = [{"width": contorno["ancho"] * 0.75, "mode": 0,
                                  "content": {"solid": {"color": contorno["rgb"]}, "render_type": "solid"}}]
        estilo["useLetterColor"] = True
        estilo["size"] = base["tamano"]
        for clave, nombre in (("negrita", "bold"), ("cursiva", "italic"), ("subrayado", "underline")):
            if base[clave]:
                estilo[nombre] = True
        if sombra:
            estilo["shadows"] = [{"diffuse": sombra["difuminado"] / 6, "angle": sombra["angulo"],
                                  "content": {"solid": {"color": sombra["rgb"]}}, "distance": sombra["distancia"],
                                  "alpha": sombra["alfa"]}]
        estilo["font"] = {"path": base["fuente"], "id": ""}
        return estilo

    def rangos_resaltados(self, texto, resaltar, base, donde):
        rangos = []
        for i, r in enumerate(resaltar):
            aqui = f"{donde}.resaltar[{i}]"
            revisar_claves(r, "resaltar", aqui)
            estilo = dict(base)
            if "color" in r:
                estilo["rgb"] = color_rgb(r["color"], aqui)
            if "tamano" in r:
                estilo["tamano"] = numero(r, "tamano", aqui, minimo=1)
            for clave in ("negrita", "cursiva", "subrayado"):
                estilo[clave] = booleano(r, clave, aqui, base[clave])
            if "palabra" in r:
                if not isinstance(r["palabra"], str) or not r["palabra"]:
                    raise ErrorCapas(f"{aqui}: «palabra» tiene que ser un texto.")
                hallados = [m.span() for m in re.finditer(re.escape(r["palabra"]), texto, re.IGNORECASE)]
                if not hallados:
                    raise ErrorCapas(f"{aqui}: «{r['palabra']}» no aparece en el texto «{texto}».")
            elif "desde" in r and "hasta" in r:
                a, b = int(numero(r, "desde", aqui, minimo=0)), int(numero(r, "hasta", aqui, minimo=0))
                if not 0 <= a < b <= len(texto):
                    raise ErrorCapas(f"{aqui}: el rango {a}-{b} no cabe en un texto de {len(texto)} caracteres.")
                hallados = [(a, b)]
            else:
                raise ErrorCapas(f"{aqui}: indica «palabra» o el rango «desde» y «hasta» (en caracteres).")
            rangos += [(a, b, estilo) for a, b in hallados]
        rangos.sort(key=lambda x: x[0])
        for (_, fin, _), (ini, _, _) in zip(rangos, rangos[1:]):
            if ini < fin:
                raise ErrorCapas(f"{donde}: dos rangos de «resaltar» se pisan.")
        return rangos

    def entrada(self, espec, duracion_segmento, donde):
        animacion = copy.deepcopy(PLANTILLAS["anim_vacia"])
        animacion["id"] = nuevo_id()
        if espec is None:
            return animacion
        if isinstance(espec, str):
            espec = {"nombre": espec}
        revisar_claves(espec, "entrada", f"{donde}.entrada", ("nombre",))
        pedido = sin_acentos(str(espec["nombre"]))
        nombres = {sin_acentos(n): n for n in PLANTILLAS["entradas"]}
        nombres.update({alias: real for alias, real in ALIAS_ENTRADA.items()})
        if pedido not in nombres:
            raise ErrorCapas(f"{donde}.entrada: no se conoce «{espec['nombre']}». Disponibles: "
                             f"{', '.join(PLANTILLAS['entradas'])} (alias: {', '.join(ALIAS_ENTRADA)}).")
        plantilla = PLANTILLAS["entradas"][nombres[pedido]]
        recurso = DATOS_CAPCUT / plantilla["path"]
        if not recurso.exists():
            self.avisos.append(f"{donde}: la animación «{plantilla['name']}» no está en la caché de CapCut de esta "
                               f"máquina; el texto queda sin animación de entrada.")
            return animacion
        segundos = numero(espec, "duracion", f"{donde}.entrada", plantilla["duration"] / 1e6, minimo=0.03)
        entrada = copy.deepcopy(plantilla)
        entrada.update(path=str(recurso), duration=min(self.us(segundos), duracion_segmento))
        animacion["animations"] = [entrada]
        return animacion

    def efecto_texto(self, espec, donde):
        """El material del efecto de texto pedido (brillo o efecto con nombre), o None si no se puede poner."""
        if espec is None:
            return None
        if isinstance(espec, str):
            espec = {"nombre": espec}
        donde = f"{donde}.efecto"
        revisar_claves(espec, "efecto", donde, ("nombre",))
        nombres = {sin_acentos(n): n for n in PLANTILLAS["efectos_texto"]}
        nombres.update(ALIAS_EFECTO)
        pedido = sin_acentos(str(espec["nombre"]))
        if pedido not in nombres:
            raise ErrorCapas(f"{donde}: no se conoce «{espec['nombre']}». Disponibles: "
                             f"{', '.join(PLANTILLAS['efectos_texto'])} (alias: {', '.join(ALIAS_EFECTO)}).")
        plantilla = PLANTILLAS["efectos_texto"][nombres[pedido]]
        es_brillo = plantilla["type"] == "bloom"
        ajustes = {"color": None, "intensidad": None, "rango": None}
        if not es_brillo and set(espec) & set(ajustes):
            raise ErrorCapas(f"{donde}: «color», «intensidad» y «rango» solo valen para los efectos de brillo, "
                             f"no para «{plantilla['name']}».")
        if "color" in espec:
            color_rgb(espec["color"], donde)
            ajustes["color"] = espec["color"].lower()
        ajustes["intensidad"] = numero(espec, "intensidad", donde, minimo=0, maximo=1)
        ajustes["rango"] = numero(espec, "rango", donde, minimo=0, maximo=1)
        recurso = DATOS_CAPCUT / plantilla["path"]
        if not recurso.exists():
            self.avisos.append(f"{donde}: el efecto «{plantilla['name']}» no está en la caché de CapCut de esta "
                               f"máquina; el texto queda sin efecto.")
            return None
        efecto = copy.deepcopy(plantilla)
        efecto.update(id=nuevo_id(), path=str(recurso))
        if es_brillo:
            for clave, campo in (("color", "color"), ("intensidad", "strength"), ("rango", "range")):
                if ajustes[clave] is not None:
                    efecto["bloom_params"][campo] = ajustes[clave]
        self.lista("effects").append(efecto)
        return efecto

    def texto(self, t, i):
        donde = f"textos[{i}]"
        revisar_claves(t, "texto", donde, ("desde", "hasta", "texto"))
        texto = t["texto"]
        if not isinstance(texto, str) or not texto.strip():
            raise ErrorCapas(f"{donde}: «texto» está vacío.")
        ini, fin = self.tramo(t, donde)
        fuente = FUENTE_SISTEMA
        if t.get("fuente"):
            fuente = str(self.medio(t["fuente"], f"{donde}.fuente")[1])
        base = {"rgb": color_rgb(t.get("color", "#FFFFFF"), donde), "tamano": numero(t, "tamano", donde, 15.0, minimo=1),
                "fuente": fuente, "negrita": booleano(t, "negrita", donde), "cursiva": booleano(t, "cursiva", donde),
                "subrayado": booleano(t, "subrayado", donde)}
        if t.get("alineacion", "centro") not in ALINEACIONES:
            raise ErrorCapas(f"{donde}: «alineacion» puede ser {', '.join(ALINEACIONES)}.")

        contorno = sombra = caja = None
        if t.get("contorno"):
            c = {} if t["contorno"] is True else t["contorno"]
            revisar_claves(c, "contorno", f"{donde}.contorno")
            contorno = {"color": c.get("color", "#000000"), "rgb": color_rgb(c.get("color", "#000000"), donde),
                        "ancho": numero(c, "ancho", donde, 0.08, minimo=0.001, maximo=1)}
        if t.get("sombra"):
            s = {} if t["sombra"] is True else t["sombra"]
            revisar_claves(s, "sombra", f"{donde}.sombra")
            sombra = {"color": s.get("color", "#000000"), "rgb": color_rgb(s.get("color", "#000000"), donde),
                      "alfa": numero(s, "alfa", donde, 0.6, minimo=0, maximo=1),
                      "distancia": numero(s, "distancia", donde, 3.0, minimo=0),
                      "angulo": numero(s, "angulo", donde, -45.0, minimo=-180, maximo=180),
                      "difuminado": numero(s, "difuminado", donde, 0.45, minimo=0, maximo=1)}
        if t.get("caja"):
            c = {} if t["caja"] is True else t["caja"]
            revisar_claves(c, "caja", f"{donde}.caja")
            color_rgb(c.get("color", "#000000"), f"{donde}.caja")
            caja = {"color": c.get("color", "#000000"), "alfa": numero(c, "alfa", donde, 1.0, minimo=0, maximo=1),
                    "radio": numero(c, "radio", donde, 0.3, minimo=0, maximo=1),
                    "ancho": numero(c, "ancho", donde, 0.14, minimo=0, maximo=1),
                    "alto": numero(c, "alto", donde, 0.14, minimo=0, maximo=1)}

        resaltados = self.rangos_resaltados(texto, t.get("resaltar") or [], base, donde)
        efecto = self.efecto_texto(t.get("efecto"), donde)
        # Un efecto con nombre (el fuego) va además dentro de cada estilo; el brillo solo como material aparte.
        en_estilo = ({"path": efecto["path"], "id": efecto["resource_id"]}
                     if efecto and efecto["type"] == "text_effect" else None)
        refs_efecto = [] if not efecto else [efecto["id"]] * (2 if en_estilo else 1)
        estilos, cursor = [], 0
        for a, b, estilo in resaltados + [(len(texto), len(texto), None)]:
            if a > cursor:
                estilos.append(self.estilo(largo_utf16(texto[:cursor]), largo_utf16(texto[:a]), base, contorno, sombra,
                                           en_estilo))
            if estilo:
                estilos.append(self.estilo(largo_utf16(texto[:a]), largo_utf16(texto[:b]), estilo, contorno, sombra,
                                           en_estilo))
            cursor = b

        material = copy.deepcopy(PLANTILLAS["mat_texto"])
        material.update(
            id=nuevo_id(), content=compacto({"styles": estilos, "text": texto}),
            text_color=t.get("color", "#FFFFFF"), font_size=base["tamano"], font_path=fuente,
            bold_width=0.008 if base["negrita"] else 0.0, italic_degree=10 if base["cursiva"] else 0,
            underline=base["subrayado"], alignment=ALINEACIONES[t.get("alineacion", "centro")],
            line_max_width=numero(t, "ancho_max", donde, 0.82, minimo=0.05, maximo=1),
            check_flag=(7 | (8 if contorno else 0) | (16 if caja else 0) | (32 if sombra else 0)
                        | (64 if efecto and not en_estilo else 0)))
        if contorno:
            material.update(border_color=contorno["color"], border_width=contorno["ancho"], border_alpha=1.0)
        if caja:
            material.update(background_style=2, background_color=caja["color"], background_alpha=caja["alfa"],
                            background_round_radius=caja["radio"], background_width=caja["ancho"],
                            background_height=caja["alto"])
        if sombra:
            angulo = math.radians(sombra["angulo"])
            material.update(has_shadow=True, shadow_color=sombra["color"], shadow_alpha=sombra["alfa"],
                            shadow_distance=sombra["distancia"], shadow_angle=sombra["angulo"],
                            shadow_smoothing=sombra["difuminado"] * 3,
                            shadow_point={"x": 0.9 * math.cos(angulo), "y": 0.9 * math.sin(angulo)})
        self.lista("texts").append(material)
        animacion = self.entrada(t.get("entrada"), fin - ini, donde)
        self.lista("material_animations").append(animacion)

        escala = numero(t, "escala", donde, 1.0, minimo=0.01)
        segmento = copy.deepcopy(PLANTILLAS["seg_texto"])
        segmento.update(id=nuevo_id(), material_id=material["id"], extra_material_refs=[animacion["id"]] + refs_efecto,
                        target_timerange={"start": ini, "duration": fin - ini})
        segmento["clip"].update(scale={"x": escala, "y": escala}, rotation=numero(t, "rotacion", donde, 0.0),
                                transform={"x": numero(t, "x", donde, 0.0), "y": numero(t, "y", donde, 0.0)})
        self.colocar(self.pista("text", nombre_pista(t, "textos", donde), ini, fin), segmento)

    # --- capas de video o imagen
    def material_visual(self, ruta, nombre, tipo, duracion, ancho, alto, audio):
        material = copy.deepcopy(PLANTILLAS["mat_video"])
        material.update(id=nuevo_id(), type=tipo, path=str(ruta), material_name=nombre, duration=duracion,
                        width=ancho, height=alto, has_audio=audio, local_material_id=str(uuid.uuid4()))
        self.lista("videos").append(material)
        return material

    def segmento_visual(self, material, ini, fin, inicio_fuente, volumen=0.0):
        segmento = copy.deepcopy(PLANTILLAS["seg_video"])
        segmento.update(id=nuevo_id(), material_id=material["id"],
                        extra_material_refs=self.clonar_extras(PLANTILLAS["extras_video"]),
                        source_timerange={"start": inicio_fuente, "duration": fin - ini},
                        target_timerange={"start": ini, "duration": fin - ini},
                        volume=volumen, last_nonzero_volume=volumen if volumen > 0 else 1.0)
        return segmento

    def escalas_de_capa(self, c, info, donde):
        """Escala inicial y final (o None) del clip. Con escala 1,0 CapCut hace entrar el medio completo en el
        lienzo; «cubrir» la sube lo justo para que no queden franjas."""
        ajuste = c.get("ajuste", "encajar")
        if ajuste not in ("encajar", "cubrir"):
            raise ErrorCapas(f"{donde}: «ajuste» puede ser encajar o cubrir.")
        if not info["ancho"] or not info["alto"]:
            raise ErrorCapas(f"{donde}: no se pudo medir el tamaño de la imagen del archivo.")
        proporcion = (info["ancho"] / info["alto"]) / (self.lienzo[0] / self.lienzo[1])
        factor = max(proporcion, 1 / proporcion) if ajuste == "cubrir" else 1.0
        escala = factor * numero(c, "escala", donde, 1.0, minimo=0.01)
        final = factor * numero(c, "escala_hasta", donde, minimo=0.01) if "escala_hasta" in c else None
        if ajuste == "cubrir":
            # Tamaño del clip en lienzos (ancho, alto) con la escala más chica del tramo.
            menor = min(escala, final if final is not None else escala)
            ancho, alto = menor * min(1.0, proporcion), menor * min(1.0, 1 / proporcion)
            x, y = abs(numero(c, "x", donde, 0.0)), abs(numero(c, "y", donde, 0.0))
            if x > ancho - 1 + 1e-6 or y > alto - 1 + 1e-6 or numero(c, "rotacion", donde, 0.0):
                self.avisos.append(f"{donde}: con esa escala, posición o rotación el clip deja de cubrir el lienzo "
                                   f"(margen: x hasta ±{max(0.0, ancho - 1):.2f}, y hasta ±{max(0.0, alto - 1):.2f}).")
        return escala, final

    def capa(self, c, i):
        donde = f"capas[{i}]"
        revisar_claves(c, "capa", donde, ("archivo", "desde"))
        origen, destino = self.medio(c["archivo"], donde)
        info = self.sonda(origen)
        if not info["video"]:
            raise ErrorCapas(f"{donde}: «{origen.name}» no tiene imagen (no es un video ni una foto).")
        es_imagen = origen.suffix.lower() in IMAGENES
        inicio_fuente = 0 if es_imagen else self.us(numero(c, "inicio_fuente", donde, 0.0, minimo=0))
        ini = self.us(numero(c, "desde", donde, minimo=0))
        if es_imagen:
            if "hasta" not in c:
                raise ErrorCapas(f"{donde}: una imagen necesita «hasta».")
            fin = self.us(numero(c, "hasta", donde, minimo=0))
        else:
            disponible = info["duracion"] - inicio_fuente
            if disponible <= 0:
                raise ErrorCapas(f"{donde}: «inicio_fuente» cae fuera de «{origen.name}» ({info['duracion'] / 1e6:.2f} s).")
            fin = self.us(numero(c, "hasta", donde, minimo=0)) if "hasta" in c else ini + disponible
            if fin - ini > disponible:
                self.avisos.append(f"{donde}: «{origen.name}» solo alcanza para {disponible / 1e6:.2f} s; "
                                   f"la capa termina en {(ini + disponible) / 1e6:.2f} s.")
                fin = ini + disponible
        ini, fin = self.recortar(ini, fin, donde)
        material = self.material_visual(destino, origen.name, "photo" if es_imagen else "video",
                                        DURACION_FOTO if es_imagen else info["duracion"], info["ancho"], info["alto"],
                                        info["audio"] and not es_imagen)
        segmento = self.segmento_visual(material, ini, fin, inicio_fuente, numero(c, "volumen", donde, 0.0, minimo=0))
        escala, escala_final = self.escalas_de_capa(c, info, donde)
        opacidad = numero(c, "opacidad", donde, 1.0, minimo=0, maximo=1)
        segmento["clip"].update(scale={"x": escala, "y": escala}, rotation=numero(c, "rotacion", donde, 0.0),
                                transform={"x": numero(c, "x", donde, 0.0), "y": numero(c, "y", donde, 0.0)},
                                alpha=opacidad)
        alfa = self.fundidos_de_capa(c, fin - ini, inicio_fuente, opacidad, donde)
        puntos = []
        if c.get("entrada_pop"):
            pop = c["entrada_pop"] if isinstance(c["entrada_pop"], dict) else {"duracion": c["entrada_pop"]}
            revisar_claves(pop, "entrada_pop", f"{donde}.entrada_pop")
            largo = min(self.us(numero(pop, "duracion", donde, 0.2, minimo=0.03)), fin - ini)
            desde = numero(pop, "desde_escala", donde, 0.6, minimo=0)
            rebote = numero(pop, "rebote", donde, 1.08, minimo=0)
            puntos = [(inicio_fuente, escala * desde), (inicio_fuente + int(largo * 0.7), escala * rebote),
                      (inicio_fuente + largo, escala)]
        if escala_final is not None:  # empuje lento y lineal hasta el final del clip
            puntos = (puntos or [(inicio_fuente, escala)]) + [(inicio_fuente + fin - ini, escala_final)]
        if puntos:
            segmento["common_keyframes"] = [self.fotogramas_clave("KFTypeScaleX", puntos)]
        if alfa:
            segmento["common_keyframes"].append(self.fotogramas_clave("KFTypeAlpha", alfa))
        pista = nombre_pista(c, "capas", donde)
        # Con fundido de entrada la capa va sobre lo que ya hay en su familia de pistas: si no, el fundido
        # quedaría tapado por el clip anterior.
        self.colocar(self.pista("video", pista, ini, fin, encima=bool(alfa and alfa[0][1] == 0.0)), segmento)
        self.capas_visuales.append((segmento, origen, pista))

    def fundidos_de_capa(self, c, largo, inicio_fuente, opacidad, donde):
        """Fotogramas clave de opacidad (`KFTypeAlpha`, la misma forma que la tarjeta del flash) para
        `fundido_entrada` y `fundido_salida`, en el tiempo del material. Vacío si no hay fundidos."""
        entra = self.us(numero(c, "fundido_entrada", donde, 0.0, minimo=0))
        sale = self.us(numero(c, "fundido_salida", donde, 0.0, minimo=0))
        if entra + sale > largo:
            proporcion = largo / (entra + sale)
            entra = self.us(entra * proporcion / 1e6)
            sale = largo - entra
            self.avisos.append(f"{donde}: los fundidos suman más que la capa ({largo / 1e6:.2f} s); se acortaron a "
                               f"{entra / 1e6:.2f} s de entrada y {sale / 1e6:.2f} s de salida.")
        puntos = []
        if entra:
            puntos += [(inicio_fuente, 0.0), (inicio_fuente + entra, opacidad)]
        if sale:
            puntos += [(inicio_fuente + largo - sale, opacidad), (inicio_fuente + largo, 0.0)]
        return puntos

    # --- sonido
    def audio(self, origen, destino, ini, fin, inicio_fuente, volumen, pista, fundido=None):
        info = self.sonda(origen)
        material = copy.deepcopy(PLANTILLAS["mat_audio"])
        material.update(id=nuevo_id(), name=origen.name, path=str(destino), duration=info["duracion"],
                        music_id=str(uuid.uuid4()), local_material_id=str(uuid.uuid4()))
        self.lista("audios").append(material)
        extra = None
        if fundido:
            desvanecer = copy.deepcopy(PLANTILLAS["fundido_audio"])
            desvanecer.update(fade_in_duration=fundido[0], fade_out_duration=fundido[1])
            extra = ("audio_fades", desvanecer)
        segmento = copy.deepcopy(PLANTILLAS["seg_audio"])
        segmento.update(id=nuevo_id(), material_id=material["id"],
                        extra_material_refs=self.clonar_extras(PLANTILLAS["extras_audio"], extra, "beats"),
                        source_timerange={"start": inicio_fuente, "duration": fin - ini},
                        target_timerange={"start": ini, "duration": fin - ini},
                        volume=volumen, last_nonzero_volume=volumen if volumen > 0 else 1.0)
        self.colocar(self.pista("audio", pista, ini, fin), segmento)

    def medio_de_audio(self, elemento, donde, clave_inicio):
        origen, destino = self.medio(elemento["archivo"], donde)
        info = self.sonda(origen)
        if not info["audio"]:
            raise ErrorCapas(f"{donde}: «{origen.name}» no tiene audio.")
        inicio_fuente = self.us(numero(elemento, clave_inicio, donde, 0.0, minimo=0))
        if info["duracion"] - inicio_fuente <= 0:
            raise ErrorCapas(f"{donde}: «{clave_inicio}» cae fuera de «{origen.name}» ({info['duracion'] / 1e6:.2f} s).")
        return origen, destino, inicio_fuente, info["duracion"] - inicio_fuente

    def sonido(self, s, i):
        donde = f"sonidos[{i}]"
        revisar_claves(s, "sonido", donde, ("archivo", "en"))
        origen, destino, inicio_fuente, disponible = self.medio_de_audio(s, donde, "desde_fuente")
        ini = self.us(numero(s, "en", donde, minimo=0))
        largo = disponible
        if "duracion" in s:
            largo = min(disponible, self.us(numero(s, "duracion", donde, minimo=0.03)))
        if ini >= self.total:
            raise ErrorCapas(f"{donde}: suena en {ini / 1e6:.2f} s y la línea de tiempo dura {self.total / 1e6:.2f} s.")
        fin = min(ini + largo, self.total)  # un efecto que pasa del final se corta ahí, sin aviso
        self.audio(origen, destino, ini, fin, inicio_fuente, numero(s, "volumen", donde, 1.0, minimo=0),
                   nombre_pista(s, "sfx", donde))

    def musica(self, m, i):
        donde = f"musica[{i}]"
        revisar_claves(m, "musica", donde, ("archivo",))
        origen, destino, inicio_fuente, disponible = self.medio_de_audio(m, donde, "desde_fuente")
        ini = self.us(numero(m, "desde", donde, 0.0, minimo=0))
        fin = self.us(numero(m, "hasta", donde, minimo=0)) if "hasta" in m else self.total
        fin = min(fin, self.total)
        if fin - ini > disponible:
            self.avisos.append(f"{donde}: «{origen.name}» solo alcanza hasta {(ini + disponible) / 1e6:.2f} s; "
                               f"la línea de tiempo dura {self.total / 1e6:.2f} s y la música no se repite.")
            fin = ini + disponible
        ini, fin = self.recortar(ini, fin, donde)
        fundido = (min(self.us(numero(m, "fundido_entrada", donde, 0.0, minimo=0)), fin - ini),
                   min(self.us(numero(m, "fundido_salida", donde, 0.0, minimo=0)), fin - ini))
        self.audio(origen, destino, ini, fin, inicio_fuente, numero(m, "volumen", donde, 1.0, minimo=0),
                   nombre_pista(m, "musica", donde), fundido)

    # --- flashes y zooms
    def corte_cercano(self, momento):
        """El segmento de la pista principal que termina en el corte más cercano, si está a 2 cuadros o menos."""
        if not self.principal:
            return None
        segmentos = self.principal["segments"]
        tolerancia = self.us(CUADROS_TOLERANCIA_CORTE / float(self.fps)) + 1
        mejor = None
        for anterior, siguiente in zip(segmentos, segmentos[1:]):
            corte = anterior["target_timerange"]["start"] + anterior["target_timerange"]["duration"]
            if abs(siguiente["target_timerange"]["start"] - corte) > 1:
                continue  # hay un hueco: no es un corte donde quepa una transición
            if abs(corte - momento) <= tolerancia and (mejor is None or abs(corte - momento) < mejor[0]):
                mejor = (abs(corte - momento), anterior)
        return mejor[1] if mejor else None

    def flash(self, f, i):
        donde = f"flashes[{i}]"
        revisar_claves(f, "flash", donde, ("en",))
        modo = f.get("modo", "auto")
        if modo not in ("auto", "transicion", "capa"):
            raise ErrorCapas(f"{donde}: «modo» puede ser auto, transicion o capa.")
        momento = self.us(numero(f, "en", donde, minimo=0))
        segmento = self.corte_cercano(momento) if modo != "capa" else None
        if modo == "transicion" and segmento is None:
            raise ErrorCapas(f"{donde}: no hay un corte de la pista principal a {CUADROS_TOLERANCIA_CORTE} cuadros o "
                             f"menos de {momento / 1e6:.2f} s. Usa «modo»: «capa» o corrige el tiempo.")
        if segmento is not None:
            transiciones = {m["id"] for m in self.lista("transitions")}
            if transiciones & set(segmento["extra_material_refs"]):
                self.avisos.append(f"{donde}: ese corte ya tiene una transición puesta en CapCut; no se agregó el flash.")
                return
            recurso = DATOS_CAPCUT / PLANTILLAS["transicion_flash"]["path"]
            if recurso.exists() or modo == "transicion":
                transicion = copy.deepcopy(PLANTILLAS["transicion_flash"])
                transicion.update(id=nuevo_id(), path=str(recurso),
                                  duration=self.us(numero(f, "duracion", donde, 2 / float(self.fps), minimo=0.03, maximo=1)))
                if not recurso.exists():
                    self.avisos.append(f"{donde}: la transición «Flash blanco» no está en la caché de CapCut; "
                                       f"CapCut tendrá que descargarla al abrir el proyecto.")
                self.lista("transitions").append(transicion)
                refs = segmento["extra_material_refs"]
                lienzos = {m["id"] for m in self.lista("canvases")}
                refs.insert(next((n for n, r in enumerate(refs) if r in lienzos), len(refs)), transicion["id"])
                self.conteo["transiciones"] += 1
                return
        # Sin corte cerca (o sin el recurso en caché): una tarjeta blanca a pantalla completa que se apaga.
        ini, fin = self.recortar(momento, momento + self.us(numero(f, "duracion", donde, 0.2, minimo=0.03, maximo=2)), donde)
        ancho, alto = self.lienzo
        destino = self.carpeta_medios / f"blanco-{ancho}x{alto}.png"
        self.generados.setdefault(destino, png_liso(ancho, alto))
        opacidad = numero(f, "opacidad", donde, 0.9, minimo=0.05, maximo=1)
        material = self.material_visual(destino, destino.name, "photo", DURACION_FOTO, ancho, alto, False)
        tarjeta = self.segmento_visual(material, ini, fin, 0)
        tarjeta["clip"]["alpha"] = opacidad
        tarjeta["common_keyframes"] = [self.fotogramas_clave("KFTypeAlpha", [(0, opacidad), (fin - ini, 0.0)])]
        self.colocar(self.pista("video", nombre_pista(f, "flashes", donde), ini, fin), tarjeta)

    def cuadro(self):
        return self.us(1 / float(self.fps))

    def limite(self, valor, limites, donde, clave):
        """El límite de clip que está a un cuadro o menos de `valor`; si no hay, falla y dice los más cercanos."""
        cerca = min(limites, key=lambda x: abs(x - valor))
        if abs(cerca - valor) > self.cuadro() + 1:
            orden = sorted(limites)
            antes = max((x for x in orden if x <= valor), default=orden[0])
            despues = min((x for x in orden if x >= valor), default=orden[-1])
            raise ErrorCapas(
                f"{donde}: «{clave}» vale {valor / 1e6:.3f} s y no cae en un límite de clip de la pista principal "
                f"(la herramienta no parte clips). Los límites más cercanos son {antes / 1e6:.3f} s y "
                f"{despues / 1e6:.3f} s. Usa uno de esos (ver --info) o haz el corte en CapCut.")
        return cerca

    def quitar_materiales_sin_uso(self, candidatos):
        usados = set()
        for pista in self.d["tracks"]:
            for s in pista["segments"]:
                usados.add(s["material_id"])
                usados.update(s.get("extra_material_refs") or [])
        sobran = set(candidatos) - usados
        for lista in self.mats.values():
            if isinstance(lista, list):
                lista[:] = [m for m in lista if not (isinstance(m, dict) and m.get("id") in sobran)]

    def otras_pistas(self):
        return [(n, pista) for n, pista in enumerate(self.d["tracks"]) if pista is not self.principal]

    def quitar_pistas(self, vacias):
        """Quita pistas propias del borrador que el recorte dejó sin nada (por ejemplo B-roll estacionado después
        del final del video). Las pistas que siguen bajan de lugar: se renumera su orden de dibujo como CapCut
        (`track_render_index` y, en video, `render_index` = posición de la pista)."""
        quitar = [id(pista) for _, pista, _ in vacias]
        antes = {id(pista): n for n, pista in enumerate(self.d["tracks"])}
        self.d["tracks"] = [t for t in self.d["tracks"] if id(t) not in quitar]
        for nuevo, pista in enumerate(self.d["tracks"]):
            viejo = antes[id(pista)]
            if viejo == nuevo:
                continue
            for s in pista["segments"]:
                if s.get("track_render_index") == viejo:
                    s["track_render_index"] = nuevo
                if pista["type"] == "video" and s.get("render_index") == viejo:
                    s["render_index"] = nuevo
        self.indice_principal = self.d["tracks"].index(self.principal)
        for n, pista, cuantos in vacias:
            nombre = f"«{pista['name']}»" if pista.get("name") else "(sin nombre)"
            self.pistas_quitadas.append(f"pista {n} {nombre} ({pista['type']}, {cuantos} elemento(s)): todo quedaba "
                                        f"fuera del recorte, se quitó con sus materiales")

    def recortar_principal(self, p, donde):
        """Deja solo los clips de la pista principal entre «desde» y «hasta» (tiempos de la línea original)
        y los corre al segundo 0. No parte clips. Las demás pistas se recortan y corren igual."""
        segmentos = self.principal["segments"]
        inicios = [s["target_timerange"]["start"] for s in segmentos]
        finales = [s["target_timerange"]["start"] + s["target_timerange"]["duration"] for s in segmentos]
        a = self.limite(self.us(numero(p, "desde", donde, minimo=0)), inicios, donde, "desde") if "desde" in p \
            else inicios[0]
        b = self.limite(self.us(numero(p, "hasta", donde, minimo=0)), finales, donde, "hasta") if "hasta" in p \
            else finales[-1]
        quedan = [s for s, x, y in zip(segmentos, inicios, finales) if x >= a and y <= b]
        if b <= a or not quedan:
            raise ErrorCapas(f"{donde}: el recorte {a / 1e6:.3f}–{b / 1e6:.3f} s no deja ningún clip.")
        sobresale = any(s["target_timerange"]["start"] + s["target_timerange"]["duration"] > b
                        for _, pista in self.otras_pistas() for s in pista["segments"])
        if len(quedan) == len(segmentos) and a == 0 and not sobresale:
            return
        fuera, vacias = [], []
        for n, pista in self.otras_pistas():
            if not pista["segments"]:
                continue
            dentro = []
            for s in pista["segments"]:
                x = s["target_timerange"]["start"]
                y = x + s["target_timerange"]["duration"]
                if x >= a and y <= b:
                    dentro.append(s)
                elif y <= a or x >= b:
                    fuera.append(s)
                else:
                    raise ErrorCapas(
                        f"{donde}: la pista {n} «{pista.get('name', '')}» ({pista['type']}) del borrador tiene un "
                        f"elemento de {x / 1e6:.3f} a {y / 1e6:.3f} s que cruza el recorte "
                        f"({a / 1e6:.3f}–{b / 1e6:.3f} s), y la herramienta no parte elementos. Ajústalo en CapCut "
                        f"o cambia el recorte.")
            if not dentro:
                vacias.append((n, pista, len(pista["segments"])))
            pista["segments"] = dentro
        if vacias:
            self.quitar_pistas(vacias)
        fuera += [s for s in segmentos if s not in quedan]
        if quedan[-1] is not segmentos[-1]:
            # La transición del último clip que queda era hacia un clip que ya no está.
            transiciones = {m["id"] for m in self.lista("transitions")}
            sobran = [r for r in quedan[-1]["extra_material_refs"] if r in transiciones]
            quedan[-1]["extra_material_refs"] = [r for r in quedan[-1]["extra_material_refs"] if r not in sobran]
            fuera.append({"material_id": None, "extra_material_refs": sobran})
        self.principal["segments"] = quedan
        for pista in self.d["tracks"]:
            for s in pista["segments"]:
                s["target_timerange"]["start"] -= a
        self.quitar_materiales_sin_uso({i for s in fuera for i in [s["material_id"], *s["extra_material_refs"]] if i})
        self.cambios_principal.append(f"recorte {a / 1e6:.3f}–{b / 1e6:.3f} s de la línea original "
                                      f"({len(quedan)} de {len(segmentos)} clips)")

    def factores_de_velocidad(self, p, donde):
        """Un factor por clip de la pista principal: «velocidad» (el mismo para todos) o «velocidades» (uno por
        clip, en orden, contados después del recorte)."""
        segmentos = self.principal["segments"]
        if "velocidad" in p and "velocidades" in p:
            raise ErrorCapas(f"{donde}: usa «velocidad» (todos los clips) o «velocidades» (una por clip), no las dos.")
        if "velocidad" in p:
            return [numero(p, "velocidad", donde, minimo=VELOCIDAD_MINIMA, maximo=VELOCIDAD_MAXIMA)] * len(segmentos)
        lista = p["velocidades"]
        if not isinstance(lista, list) or len(lista) != len(segmentos):
            cuantas = len(lista) if isinstance(lista, list) else "algo que no es una lista"
            raise ErrorCapas(f"{donde}: «velocidades» tiene que ser una lista con una velocidad por clip de la pista "
                             f"principal, en orden y contando después del recorte: hacen falta {len(segmentos)} y "
                             f"vienen {cuantas}. Mira los clips con --info --plan.")
        return [numero({f"velocidades[{i}]": v}, f"velocidades[{i}]", donde, minimo=VELOCIDAD_MINIMA,
                       maximo=VELOCIDAD_MAXIMA) for i, v in enumerate(lista)]

    def acelerar_principal(self, p, donde):
        """Cambia la velocidad de los clips de la pista principal sin tocar sus cortes de origen: la misma para
        todos («velocidad») o una por clip («velocidades»). Se escribe como en «1126 (1)», hecho en CapCut:
        `speed` en el clip y en su material `speeds`, y la duración en la línea = duración de origen / velocidad.
        `is_tone_modify` queda en false, que es como CapCut conserva el tono de la voz."""
        factores = self.factores_de_velocidad(p, donde)
        segmentos = self.principal["segments"]
        seguidos = segmentos[0]["target_timerange"]["start"] == 0 and all(
            a["target_timerange"]["start"] + a["target_timerange"]["duration"] == b["target_timerange"]["start"]
            for a, b in zip(segmentos, segmentos[1:]))
        if all(abs(f - 1.0) < 1e-9 for f in factores) and seguidos:
            return
        # With speed 1 everywhere the track is still compacted (first clip at 0, no gaps) when it was not:
        # transcribir_linea.py always writes the words on that compacted timeline.
        velocidades = {m["id"]: m for m in self.lista("speeds")}
        materiales = {m["id"]: m for m in self.lista("videos")}
        nudos, exacto, cursor = [], float(segmentos[0]["target_timerange"]["start"]), None
        for s, factor in zip(segmentos, factores):
            tramo, fuente = s["target_timerange"], s["source_timerange"]
            viejo_ini, viejo_fin = tramo["start"], tramo["start"] + tramo["duration"]
            if cursor is None:
                # The first clip starts at 0: a few leading frames of nothing (a cut that starts at 0.067 s)
                # would show as black, and transcribir_linea.py also puts the first clip at 0.
                if viejo_ini:
                    self.avisos.append(f"{donde}: el primer clip empezaba en {viejo_ini / 1e6:.3f} s; con la "
                                       f"velocidad cambiada empieza en 0.")
                cursor, exacto = 0, 0.0
            elif viejo_ini != nudos[-1][0]:
                self.avisos.append(f"{donde}: había un hueco antes del clip de {viejo_ini / 1e6:.3f} s; con la "
                                   f"velocidad cambiada los clips quedan seguidos.")
            if materiales.get(s["material_id"], {}).get("type") == "photo":
                # Una imagen no tiene velocidad: se acorta lo que dura.
                exacto += tramo["duration"] / factor
            else:
                propio = [velocidades[r] for r in s["extra_material_refs"] if r in velocidades]
                velocidad = s.get("speed") or 1.0
                if abs(factor - 1.0) >= 1e-9:
                    if any(m.get("mode") or m.get("curve_speed") for m in propio):
                        raise ErrorCapas(f"{donde}: el clip de {viejo_ini / 1e6:.3f} s tiene una curva de velocidad "
                                         f"hecha en CapCut; la herramienta no la cambia.")
                    velocidad = round(velocidad * factor, 6)
                    if not propio:
                        propio = [copy.deepcopy(dict(PLANTILLAS["extras_video"])["speeds"])]
                        propio[0]["id"] = nuevo_id()
                        self.lista("speeds").append(propio[0])
                        s["extra_material_refs"].insert(0, propio[0]["id"])
                    for m in propio:
                        m["speed"] = velocidad
                    s["speed"] = velocidad
                    if s.get("is_tone_modify"):
                        self.avisos.append(f"{donde}: el clip de {viejo_ini / 1e6:.3f} s tiene activado el cambio de "
                                           f"tono en CapCut: su voz va a cambiar de tono con la velocidad.")
                exacto += fuente["duration"] / velocidad
            # Cada límite se ajusta al cuadro sobre el tiempo acumulado exacto: el error no se acumula.
            final = max(self.us(exacto / 1e6), cursor + self.cuadro())
            if materiales.get(s["material_id"], {}).get("type") == "photo":
                fuente["duration"] = final - cursor
            tramo["start"], tramo["duration"] = cursor, final - cursor
            nudos.append((viejo_fin, final))
            if len(nudos) == 1:
                nudos.insert(0, (viejo_ini, cursor))
            cursor = final

        def nuevo_tiempo(viejo):
            """Dónde cae en la línea nueva un instante de la línea anterior (por tramos, clip a clip)."""
            if viejo <= nudos[0][0]:
                return self.us(viejo / 1e6 / factores[0])
            for (v0, n0), (v1, n1) in zip(nudos, nudos[1:]):
                if viejo <= v1:
                    return n0 if v1 == v0 else self.us((n0 + (viejo - v0) * (n1 - n0) / (v1 - v0)) / 1e6)
            return self.us((nudos[-1][1] + (viejo - nudos[-1][0]) / factores[-1]) / 1e6)

        # Lo que hay en otras pistas se corre a donde cae ahora su momento. Un texto se estira o se encoge con
        # los clips; un elemento con audio o video propio no cambia de velocidad, así que solo se puede correr
        # si en su tramo la línea no cambia de ritmo (clips a velocidad 1). Si no, quedaría desfasado: falla.
        for n, pista in self.otras_pistas():
            for s in pista["segments"]:
                tramo = s["target_timerange"]
                a, b = nuevo_tiempo(tramo["start"]), nuevo_tiempo(tramo["start"] + tramo["duration"])
                if s.get("source_timerange"):
                    if abs((b - a) - tramo["duration"]) > self.cuadro():
                        x, y = tramo["start"] / 1e6, (tramo["start"] + tramo["duration"]) / 1e6
                        raise ErrorCapas(
                            f"{donde}: el borrador tiene otras pistas con audio o video propio que no se pueden correr "
                            f"sin desfasarse: en la pista {n} «{pista.get('name', '')}» ({pista['type']}), el elemento "
                            f"de {x:.3f} a {y:.3f} s abarca clips con la velocidad cambiada, y la herramienta no cambia "
                            f"su velocidad. Deja esos clips a 1, quita ese elemento del borrador o usa uno que solo "
                            f"tenga el corte.")
                    tramo["start"] = a
                else:
                    tramo["start"], tramo["duration"] = a, max(b - a, self.cuadro())
        if "velocidades" in p:
            self.cambios_principal.append("velocidades por clip (" + ", ".join(f"×{f:g}" for f in factores) + ")")
        else:
            self.cambios_principal.append(f"velocidad ×{factores[0]:g}")

    def ajustar_principal(self, p):
        """Pista principal: recorte por límites de clip, velocidad y volumen de la voz, en ese orden.
        Nunca parte un clip ni cambia su rango de origen."""
        donde = "principal"
        revisar_claves(p, "principal", donde)
        tramos = p.get("tramos") or []
        if not set(p) & {"desde", "hasta", "velocidad", "velocidades", "volumen"} and not tramos:
            raise ErrorCapas(f"{donde}: indica «desde», «hasta», «velocidad», «velocidades», «volumen» o «tramos».")
        if not isinstance(tramos, list):
            raise ErrorCapas(f"{donde}: «tramos» tiene que ser una lista.")
        if not self.principal:
            raise ErrorCapas(f"{donde}: el borrador no tiene pista principal de video.")
        self.origen_principal = {s["id"]: (s["target_timerange"]["start"],
                                           s["target_timerange"]["start"] + s["target_timerange"]["duration"])
                                 for s in self.principal["segments"]}
        if "desde" in p or "hasta" in p:
            self.recortar_principal(p, donde)
        if "velocidad" in p or "velocidades" in p:
            self.acelerar_principal(p, donde)
        if self.cambios_principal:
            # Desde acá, todos los tiempos del plan son los de esta línea de tiempo final.
            self.total = self.d["duration"] = max(
                s["target_timerange"]["start"] + s["target_timerange"]["duration"]
                for pista in self.d["tracks"] for s in pista["segments"])
            if self.d.get("time_marks") or (self.d.get("config") or {}).get("export_range"):
                self.avisos.append(f"{donde}: el borrador tiene marcas de tiempo o un rango de exportación hechos en "
                                   f"CapCut; quedaron con los tiempos de la línea original.")
        segmentos = self.principal["segments"]
        nuevos = {}
        if "volumen" in p:
            general = numero(p, "volumen", donde, minimo=0, maximo=VOLUMEN_MAXIMO)
            nuevos = {s["id"]: general for s in segmentos}
        inicios = [s["target_timerange"]["start"] for s in segmentos]
        finales = [s["target_timerange"]["start"] + s["target_timerange"]["duration"] for s in segmentos]
        for i, tramo in enumerate(tramos):
            aqui = f"{donde}.tramos[{i}]"
            revisar_claves(tramo, "tramo_principal", aqui, ("desde", "hasta", "volumen"))
            ini, fin = self.us(numero(tramo, "desde", aqui, minimo=0)), self.us(numero(tramo, "hasta", aqui, minimo=0))
            volumen = numero(tramo, "volumen", aqui, minimo=0, maximo=VOLUMEN_MAXIMO)
            cerca_ini, cerca_fin = min(inicios, key=lambda x: abs(x - ini)), min(finales, key=lambda x: abs(x - fin))
            if abs(cerca_ini - ini) > 2 or abs(cerca_fin - fin) > 2 or cerca_fin <= cerca_ini:
                raise ErrorCapas(
                    f"{aqui}: el tramo {ini / 1e6:.3f}–{fin / 1e6:.3f} s no coincide con los límites de los clips de la "
                    f"pista principal, y la herramienta no parte clips. El clip que empieza más cerca de «desde» "
                    f"empieza en {cerca_ini / 1e6:.3f} s; el que termina más cerca de «hasta» termina en "
                    f"{cerca_fin / 1e6:.3f} s. Usa esos tiempos (son los de la línea de tiempo final: ver --info "
                    f"con --plan) o haz el corte en CapCut.")
            for s, a, b in zip(segmentos, inicios, finales):
                if a >= cerca_ini and b <= cerca_fin:
                    nuevos[s["id"]] = volumen
        for s in segmentos:
            if s["id"] in nuevos and (s["volume"], s["last_nonzero_volume"]) != (nuevos[s["id"]],) * 2:
                # CapCut guarda los dos campos iguales en los clips de la pista principal, también en silencio.
                s["volume"] = s["last_nonzero_volume"] = nuevos[s["id"]]
                self.conteo["volumen"] += 1

    def zoom(self, z, i):
        donde = f"zooms[{i}]"
        revisar_claves(z, "zoom", donde, ("desde", "hasta", "escala_desde", "escala_hasta"))
        if not self.principal:
            raise ErrorCapas(f"{donde}: el borrador no tiene pista principal de video.")
        ini, fin = self.tramo(z, donde)
        e0, e1 = numero(z, "escala_desde", donde, minimo=0.01), numero(z, "escala_hasta", donde, minimo=0.01)
        hechos = saltados = 0
        for segmento in self.principal["segments"]:
            tramo, fuente = segmento["target_timerange"], segmento.get("source_timerange") or {"start": 0}
            a, b = max(ini, tramo["start"]), min(fin, tramo["start"] + tramo["duration"])
            if b <= a:
                continue
            ajenos = [k for k in segmento["common_keyframes"]
                      if k["property_type"] in ("KFTypeScaleX", "KFTypeScaleY") and k["id"] not in self.nuevos]
            if ajenos:
                self.avisos.append(f"{donde}: el clip de {tramo['start'] / 1e6:.2f} s ya tiene fotogramas clave de "
                                   f"escala hechos en CapCut; no se tocó.")
                saltados += 1
                continue
            base, velocidad = segmento["clip"]["scale"], segmento.get("speed") or 1.0
            puntos = []
            for momento in (a, b):
                avance = (momento - ini) / (fin - ini)
                # CapCut guarda el fotograma clave en el tiempo del material, no en el de la línea de tiempo.
                # Con otra velocidad el clip puede pasarse una fracción de cuadro de su fuente: no se sale de ella.
                en_fuente = min(round((momento - tramo["start"]) * velocidad), fuente.get("duration", tramo["duration"]))
                puntos.append((fuente["start"] + en_fuente, e0 + (e1 - e0) * avance))
            propiedades = [("KFTypeScaleX", base["x"])]
            if not (segmento.get("uniform_scale") or {}).get("on", True):
                propiedades.append(("KFTypeScaleY", base["y"]))
            for propiedad, factor in propiedades:
                grupo = next((k for k in segmento["common_keyframes"] if k["property_type"] == propiedad), None)
                previos = [(p["time_offset"], p["values"][0]) for p in grupo["keyframe_list"]] if grupo else []
                nuevo = self.fotogramas_clave(propiedad, previos + [(t, v * factor) for t, v in puntos])
                if grupo:
                    segmento["common_keyframes"].remove(grupo)
                segmento["common_keyframes"].append(nuevo)
                self.nuevos.add(nuevo["id"])
            hechos += 1
        if not hechos and not saltados:
            self.avisos.append(f"{donde}: no cae sobre ningún clip de la pista principal.")
        self.conteo["zooms"] += hechos

    # --- textos del borrador que se quitan
    def quitar_textos(self, pedidos):
        """Quita de la copia cada texto del borrador cuyo contenido es exactamente uno de `pedidos`, con sus
        materiales. No toca nada más: la pista queda (vacía si era lo único que tenía)."""
        donde = "quitar_textos"
        if not isinstance(pedidos, list) or not all(isinstance(t, str) and t for t in pedidos):
            raise ErrorCapas(f"{donde}: tiene que ser una lista de textos exactos, por ejemplo [\"Texto predeterminado\"].")
        contenidos = {}
        for material in self.lista("texts"):
            try:
                contenidos[material["id"]] = json.loads(material["content"])["text"]
            except (ValueError, KeyError, TypeError):
                contenidos[material["id"]] = material.get("content")
        hallados, fuera = Counter(), []
        for pista in self.d["tracks"]:
            if pista["type"] != "text":
                continue
            quedan = []
            for s in pista["segments"]:
                texto = contenidos.get(s["material_id"])
                if texto in pedidos:
                    hallados[texto] += 1
                    fuera.append(s)
                else:
                    quedan.append(s)
            pista["segments"] = quedan
        self.quitar_materiales_sin_uso({i for s in fuera for i in [s["material_id"], *s["extra_material_refs"]]})
        self.conteo["textos_quitados"] = len(fuera)
        for texto in dict.fromkeys(pedidos):
            if not hallados[texto]:
                self.avisos.append(f"{donde}: no hay ningún texto «{texto}» en la línea de tiempo; no se quitó nada "
                                   f"por él.")

    # --- color
    def ajuste_de_color(self, valores):
        """Los materiales del ajuste «Ajustar» de CapCut para un clip, con la forma de «1122 LOOK 00»."""
        plantilla = PLANTILLAS["ajuste_color"]
        materiales = []
        for tipo, version, *extra in plantilla["tipos"]:
            efecto = copy.deepcopy(plantilla["efecto"])
            efecto.update(id=nuevo_id(), type=tipo, version=version, value=valores.get(tipo, 0.0))
            efecto.update(extra[0] if extra else {})
            for campo in ("path", "lumi_hub_path"):
                if efecto[campo]:
                    efecto[campo] = str(DATOS_CAPCUT / efecto[campo])
            self.lista("effects").append(efecto)
            materiales.append(efecto)
        return materiales

    def color(self, c):
        """Ajuste de color («Ajustar» de CapCut) en cada clip de las pistas pedidas, con un look común y, si se
        pide, una compensación de exposición y balance de blancos medida en un cuadro de cada clip."""
        donde = "color"
        revisar_claves(c, "color", donde)
        look = c.get("look") or {}
        revisar_claves(look, "look", f"{donde}.look")
        look = {k: numero(look, k, f"{donde}.look", minimo=-1, maximo=1) for k in look}
        compensar = booleano(c, "compensar", donde, False)
        pistas = c.get("pistas", ["principal"])
        if not isinstance(pistas, list) or not pistas or not set(pistas) <= set(PISTAS_COLOR):
            raise ErrorCapas(f"{donde}: «pistas» tiene que ser una lista con {' y/o '.join(PISTAS_COLOR)}.")
        if not look and not compensar:
            raise ErrorCapas(f"{donde}: indica valores en «look» o «compensar»: true.")
        recurso = DATOS_CAPCUT / PLANTILLAS["ajuste_color"]["efecto"]["path"]
        if not recurso.exists():
            self.avisos.append(f"{donde}: el recurso del ajuste de CapCut no está en la caché de esta máquina "
                               f"({recurso}); CapCut tendrá que descargarlo al abrir el proyecto.")

        # (segmento, archivo del medio, segundo del cuadro a medir, cómo se llama en los avisos)
        objetivos = []
        if "principal" in pistas:
            if not self.principal:
                raise ErrorCapas(f"{donde}: el borrador no tiene pista principal de video.")
            materiales = {m["id"]: m for m in self.lista("videos")}
            for s in self.principal["segments"]:
                material, fuente = materiales.get(s["material_id"], {}), s.get("source_timerange") or {}
                segundo = 0.0 if material.get("type") == "photo" else \
                    (fuente.get("start", 0) + fuente.get("duration", 0) / 2) / 1e6
                objetivos.append((s, material.get("path") or "", segundo,
                                  f"clip de {s['target_timerange']['start'] / 1e6:.3f} s"))
        if "broll" in pistas:
            # Flashes and the red strokes (transparent ProRes 4444) are graphics: an adjustment measured on a
            # mostly transparent frame reads as black and would tint them.
            capas = [(s, o, p) for s, o, p in self.capas_visuales if not p.startswith(("flashes", "trazos"))]
            if not capas:
                self.avisos.append(f"{donde}: se pidió «broll» pero el plan no trae capas fuera de «flashes».")
            for s, origen, pista in capas:
                fuente = s["source_timerange"]
                segundo = 0.0 if origen.suffix.lower() in IMAGENES else (fuente["start"] + fuente["duration"] / 2) / 1e6
                objetivos.append((s, str(origen), segundo, f"capa «{origen.name}» en {s['target_timerange']['start'] / 1e6:.3f} s"))

        efectos = {m["id"]: m for m in self.lista("effects")}
        tipos = {t[0] for t in PLANTILLAS["ajuste_color"]["tipos"]}
        listos, hlg, sin_medir = [], [], []
        for s, ruta, segundo, etiqueta in objetivos:
            if any(efectos[r]["type"] in tipos for r in s["extra_material_refs"] if r in efectos):
                self.avisos.append(f"{donde}: el {etiqueta} ya tiene un ajuste de color hecho en CapCut; no se tocó.")
                continue
            medida = None
            if compensar:
                archivo = Path(ruta) if ruta else None
                if not archivo or not archivo.is_file():
                    sin_medir.append(etiqueta)
                elif self.sonda(archivo)["transferencia"] == TRANSFERENCIA_HLG:
                    hlg.append(f"{etiqueta} ({archivo.name})")
                else:
                    try:
                        medida = medir(str(archivo), segundo)
                    except (subprocess.CalledProcessError, OSError, IndexError, ZeroDivisionError):
                        sin_medir.append(etiqueta)
            listos.append((s, medida))
        medidas = [m for _, m in listos if m]
        ref = None
        if medidas:
            mediana = lambda k: sorted(m[k] for m in medidas)[len(medidas) // 2]
            ref = dict(rb=mediana("rb"), gcast=mediana("gcast"))
        canvases = {m["id"] for m in self.lista("canvases")}
        for s, medida in listos:
            valores = valores_de_ajuste(look, compensacion(medida, 1.0, ref) if medida else None)
            refs = [m["id"] for m in self.ajuste_de_color(valores)]
            # Van donde los pone CapCut: después de velocidad y marcador, antes del lienzo.
            pos = next((n for n, r in enumerate(s["extra_material_refs"]) if r in canvases),
                       len(s["extra_material_refs"]))
            s["extra_material_refs"][pos:pos] = refs
            s["enable_adjust"] = True
            self.conteo["color"] += 1
            self.conteo["compensados"] += bool(medida)
        if hlg:
            self.avisos.append(f"{donde}: {len(hlg)} clip(s) en HDR HLG ({TRANSFERENCIA_HLG}) llevan solo el look, sin "
                               f"compensación (se mide en SDR): {'; '.join(hlg)}.")
        if sin_medir:
            self.avisos.append(f"{donde}: no se pudo leer un cuadro de {len(sin_medir)} clip(s); llevan solo el look: "
                               f"{'; '.join(sin_medir)}.")

    # --- todo el plan
    def aplicar(self, plan):
        revisar_claves(plan, "plan", "plan")
        if plan.get("quitar_textos") is not None:
            # Primero: así un texto que se va no estorba al recorte ni a la velocidad.
            self.quitar_textos(plan["quitar_textos"])
        if plan.get("principal") is not None:
            self.ajustar_principal(plan["principal"])
        musica = plan.get("musica") or []
        grupos = [("zooms", "desde", self.zoom, plan.get("zooms") or []),
                  ("capas", "desde", self.capa, plan.get("capas") or []),
                  ("flashes", "en", self.flash, plan.get("flashes") or []),
                  ("textos", "desde", self.texto, plan.get("textos") or []),
                  ("sonidos", "en", self.sonido, plan.get("sonidos") or []),
                  ("musica", "desde", self.musica, [musica] if isinstance(musica, dict) else musica)]

        def momento(par, clave):
            valor = par[1].get(clave) if isinstance(par[1], dict) else None
            return valor if isinstance(valor, (int, float)) and not isinstance(valor, bool) else 0

        for nombre, clave, agregar, elementos in grupos:
            if not isinstance(elementos, list):
                raise ErrorCapas(f"«{nombre}» tiene que ser una lista.")
            # Se colocan por orden de inicio: así el reparto en «pista», «pista_2»… usa las pistas justas
            # (tantas como elementos se encimen a la vez), venga el plan en el orden que venga.
            for i, elemento in sorted(enumerate(elementos), key=lambda par: momento(par, clave)):
                agregar(elemento, i)
        if plan.get("color") is not None:
            self.color(plan["color"])
        self.cerrar()
        return self

    def cerrar(self):
        """Ordena cada pista y numera el orden de dibujo como lo hace CapCut."""
        usados = [s.get("render_index", 0) for t in self.d["tracks"] if t["type"] == "text"
                  for s in t["segments"] if s["id"] not in self.nuevos]
        siguiente = max([PRIMER_INDICE_TEXTO - 1] + [u for u in usados if u >= PRIMER_INDICE_TEXTO]) + 1
        for pista in self.tocadas:
            indice = self.d["tracks"].index(pista)
            pista["segments"].sort(key=lambda s: s["target_timerange"]["start"])
            for segmento in pista["segments"]:
                if segmento["id"] not in self.nuevos:
                    continue
                segmento["track_render_index"] = indice
                if pista["type"] == "text":
                    segmento["render_index"] = siguiente
                    siguiente += 1
                elif pista["type"] == "video":
                    segmento["render_index"] = indice
        for (pedida, usada), cuantos in self.movidos.items():
            self.avisos.append(f"{cuantos} elemento(s) de la pista «{pedida}» se pisaban con otro y quedaron en «{usada}».")


def verificar(linea):
    """Comprueba la línea de tiempo sin abrir CapCut. Devuelve (problemas, medios que no están en el disco)."""
    problemas, faltan = [], []
    ids = {m["id"] for lista in linea["materials"].values() if isinstance(lista, list)
           for m in lista if isinstance(m, dict) and "id" in m}
    for n, pista in enumerate(linea["tracks"]):
        etiqueta = f"pista {n} «{pista.get('name', '')}»"
        fin_anterior = None
        for segmento in sorted(pista["segments"], key=lambda s: s["target_timerange"]["start"]):
            tramo = segmento["target_timerange"]
            if segmento["material_id"] not in ids:
                problemas.append(f"{etiqueta}: un segmento apunta a un material que no existe ({segmento['material_id']}).")
            for ref in segmento.get("extra_material_refs", []):
                if ref not in ids:
                    problemas.append(f"{etiqueta}: un segmento apunta a un material auxiliar que no existe ({ref}).")
            if fin_anterior is not None and tramo["start"] < fin_anterior:
                problemas.append(f"{etiqueta}: dos segmentos se pisan en {tramo['start'] / 1e6:.3f} s.")
            fin_anterior = tramo["start"] + tramo["duration"]
    for tipo in ("videos", "audios"):
        for material in linea["materials"].get(tipo, []):
            ruta = material.get("path") or ""
            if ruta and not ruta.startswith("##") and ruta not in faltan and not Path(ruta).exists():
                faltan.append(ruta)
    return problemas, faltan


# ---------- lectura del borrador de origen ----------
def carpeta_del_borrador(origen):
    carpeta = Path(origen).expanduser()
    if not (carpeta.is_dir() and (carpeta / "draft_info.json").exists()):
        carpeta = DRAFTS / origen
    if not (carpeta / "draft_info.json").is_file():
        raise ErrorCapas(f"No se encontró el borrador «{origen}» (ni como ruta ni en {DRAFTS}).")
    return carpeta


def lineas_del_borrador(carpeta):
    """(project.json o None, [líneas de tiempo]). Los borradores antiguos tienen una sola, en la raíz."""
    archivo = carpeta / "Timelines/project.json"
    if not archivo.is_file():
        return None, [{"id": None, "name": "(única)", "json": carpeta / "draft_info.json", "principal": True}]
    proyecto = leer_json(archivo)
    lineas = [{"id": t["id"], "name": t.get("name", ""), "json": carpeta / "Timelines" / t["id"] / "draft_info.json",
               "principal": t["id"] == proyecto.get("main_timeline_id"), "datos": t}
              for t in proyecto.get("timelines", []) if not t.get("is_marked_delete")]
    if not lineas:
        raise ErrorCapas(f"El borrador «{carpeta.name}» no tiene líneas de tiempo.")
    return proyecto, lineas


def elegir_linea(lineas, pedida):
    listado = ", ".join(f"«{t['name']}»" + (" (principal)" if t["principal"] else "") for t in lineas)
    if pedida is None:
        if len(lineas) == 1:
            return lineas[0]
        raise ErrorCapas(f"El borrador tiene varias líneas de tiempo: {listado}. Indica una con --linea.")
    for criterio in (lambda t: t["name"] == pedida, lambda t: sin_acentos(t["name"]) == sin_acentos(pedida),
                     lambda t: (t["id"] or "").lower().startswith(pedida.lower())):
        halladas = [t for t in lineas if criterio(t)]
        if len(halladas) == 1:
            return halladas[0]
    raise ErrorCapas(f"No hay una línea de tiempo «{pedida}». Disponibles: {listado}.")


def describir_segmento(segmento, materiales):
    tipo, material = materiales.get(segmento["material_id"], ("", {}))
    if tipo == "texts":
        try:
            return "«" + json.loads(material["content"])["text"].replace("\n", " ⏎ ") + "»"
        except (ValueError, KeyError):
            return "(texto)"
    return material.get("path") or material.get("name") or f"({tipo or 'sin material'})"


def informar(carpeta, pedida, archivo_plan=None):
    """Muestra el borrador. Con un plan, muestra la línea de tiempo FINAL: la que deja su bloque «principal»
    (recorte y velocidad), que es sobre la que van todos los tiempos del plan. No escribe nada."""
    proyecto, lineas = lineas_del_borrador(carpeta)
    print(f"Borrador: {carpeta.name}\nCarpeta:  {carpeta}")
    principal = None
    if archivo_plan:
        principal = leer_plan(archivo_plan).get("principal")
        lineas = [elegir_linea(lineas, pedida)]
    for linea in ([elegir_linea(lineas, pedida)] if pedida else lineas):
        d = leer_json(linea["json"])
        original, final = d["duration"], None
        if principal is not None:
            final = Montaje(d, carpeta, carpeta)
            final.ajustar_principal(principal)
        materiales = {m["id"]: (tipo, m) for tipo, lista in d["materials"].items() if isinstance(lista, list)
                      for m in lista if isinstance(m, dict) and "id" in m}
        lienzo = d.get("canvas_config") or {}
        version = (d.get("last_modified_platform") or {}).get("app_version", "?")
        print(f"\nLínea de tiempo «{linea['name']}»{' (principal)' if linea['principal'] else ''}: "
              f"{d['duration'] / 1e6:.3f} s, {lienzo.get('width')}×{lienzo.get('height')}, {d.get('fps')} fps, "
              f"CapCut {version}, formato {d.get('new_version')}")
        if final and final.cambios_principal:
            print(f"  Línea de tiempo FINAL según «principal» del plan: {', '.join(final.cambios_principal)}. "
                  f"Dura {d['duration'] / 1e6:.3f} s (la original, {original / 1e6:.3f} s). Los tiempos del plan van "
                  f"sobre estos límites; «original» es dónde estaba cada clip.")
        elif archivo_plan:
            print("  El plan no trae recorte ni velocidad en «principal»: la línea de tiempo final es esta misma.")
        for n, pista in enumerate(d["tracks"]):
            nombre = f"«{pista['name']}»" if pista.get("name") else "(sin nombre)"
            print(f"  Pista {n}: {pista['type']} {nombre}, {len(pista['segments'])} segmento(s)")
            for k, segmento in enumerate(pista["segments"], 1):
                tramo, fuente = segmento["target_timerange"], segmento.get("source_timerange")
                de_fuente = (f"  fuente {fuente['start'] / 1e6:8.3f}–{(fuente['start'] + fuente['duration']) / 1e6:8.3f}"
                             if fuente else "")
                antes = final.origen_principal.get(segmento["id"]) if final and final.cambios_principal else None
                de_origen = (f"  ×{segmento.get('speed') or 1.0:g}  original {antes[0] / 1e6:8.3f}–{antes[1] / 1e6:8.3f}"
                             if antes else "")
                print(f"    {k:3d}  {tramo['start'] / 1e6:8.3f} → {(tramo['start'] + tramo['duration']) / 1e6:8.3f} s"
                      f"{de_origen}{de_fuente}  {describir_segmento(segmento, materiales)}")
        if final:
            for frase in final.pistas_quitadas:
                print(f"  Recorte: {frase}.")
            for aviso in final.avisos:
                print(f"  Aviso: {aviso}")


def leer_plan(archivo):
    archivo = Path(archivo).expanduser().resolve()
    if not archivo.is_file():
        raise ErrorCapas(f"No existe el plan «{archivo}».")
    try:
        plan = json.loads(archivo.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ErrorCapas(f"El plan «{archivo.name}» no es un JSON válido: {error}")
    if not isinstance(plan, dict):
        raise ErrorCapas(f"El plan «{archivo.name}» tiene que ser un objeto JSON.")
    return plan


# ---------- escritura de la copia ----------
def escribir_copia(carpeta, destino, proyecto, linea, d, montaje, plan):
    """Copia el borrador a `destino` (una carpeta vacía recién creada) y deja ahí la línea de tiempo `d`.
    Sigue el mismo procedimiento que un montador anterior (montar_en_capcut.py), cuyas copias abrieron bien."""
    try:
        shutil.copytree(carpeta, destino, ignore=shutil.ignore_patterns(".locked"), dirs_exist_ok=True)
    except shutil.Error as error:
        raise ErrorCapas(f"No se pudo copiar el borrador (¿CapCut lo está guardando?): {str(error)[:300]}")
    ahora = int(time.time() * 1e6)
    reemplazos = []
    if proyecto:
        id_tl, nuevo_tl = linea["id"], nuevo_id()
        for otra in proyecto.get("timelines", []):
            if otra["id"] != id_tl:
                shutil.rmtree(destino / "Timelines" / otra["id"], ignore_errors=True)
                reemplazos.append((otra["id"], nuevo_tl))
        carpeta_tl = destino / "Timelines" / nuevo_tl
        (destino / "Timelines" / id_tl).rename(carpeta_tl)
        # Caché incremental de la edición anterior; sin ella CapCut lee draft_info.json.
        shutil.rmtree(carpeta_tl / "attachment", ignore_errors=True)
        shutil.rmtree(destino / "attachment", ignore_errors=True)
        # La raíz del borrador refleja su línea de tiempo principal.
        for anexo in ANEXOS:
            if (carpeta_tl / anexo).exists():
                shutil.copyfile(carpeta_tl / anexo, destino / anexo)
        if (carpeta_tl / "common_attachment").is_dir():
            shutil.rmtree(destino / "common_attachment", ignore_errors=True)
            shutil.copytree(carpeta_tl / "common_attachment", destino / "common_attachment")
        carpetas = (destino, carpeta_tl)
        (destino / "Timelines/project.json").write_text(compacto({
            **proyecto, "main_timeline_id": id_tl, "timelines": [{**linea["datos"], "update_time": ahora}]}))
        (destino / "Timelines/project.json.bak").unlink(missing_ok=True)
        (destino / "timeline_layout.json").write_text(compacto({
            "dockItems": [{"dockIndex": 0, "ratio": 1, "timelineIds": [id_tl], "timelineNames": [linea["name"]]}],
            "layoutOrientation": 1}))
        reemplazos += [(id_tl, nuevo_tl), (proyecto["id"], nuevo_id())]
    else:
        carpetas = (destino,)
        if d.get("id"):
            reemplazos.append((d["id"], nuevo_id()))
    texto = compacto(d)
    for lugar in carpetas:
        for archivo in ARCHIVOS_JSON:
            (lugar / archivo).write_text(texto)

    # Identidad propia, para que CapCut no confunda la copia con el original.
    for archivo in destino.rglob("*"):
        if archivo.is_file() and archivo.suffix in (".json", ".bak", ".tmp", ".extra"):
            crudo = nuevo = archivo.read_bytes()
            for viejo, reemplazo in reemplazos:
                nuevo = nuevo.replace(viejo.encode(), reemplazo.encode())
            if nuevo != crudo:
                archivo.write_bytes(nuevo)

    for origen, copia in montaje.medios.items():
        copia.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origen, copia)
    for copia, contenido in montaje.generados.items():
        copia.parent.mkdir(parents=True, exist_ok=True)
        copia.write_bytes(contenido)
    (destino / CARPETA_MEDIOS).mkdir(parents=True, exist_ok=True)
    (destino / CARPETA_MEDIOS / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2))
    (destino / MARCA).write_text(json.dumps(
        {"herramienta": "capas_capcut.py", "origen": str(carpeta), "linea": linea["name"],
         "creado": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False, indent=2))

    archivo_meta = destino / "draft_meta_info.json"
    if archivo_meta.is_file():
        meta = leer_json(archivo_meta)
        meta.update(draft_id=nuevo_id(), draft_name=destino.name, draft_fold_path=str(destino),
                    draft_root_path=str(destino.parent), tm_draft_modified=ahora, tm_duration=d["duration"])
        archivo_meta.write_text(compacto(meta))


def resumen(d, montaje):
    print(f"Línea de tiempo: {d['duration'] / 1e6:.2f} s")
    for n, pista in enumerate(d["tracks"]):
        nuevos = sum(1 for s in pista["segments"] if s["id"] in montaje.nuevos)
        nombre = f"«{pista['name']}»" if pista.get("name") else "(sin nombre)"
        detalle = f", {nuevos} nuevo(s)" if nuevos else ""
        if n == montaje.indice_principal:
            detalle = (f", pista principal del corte: {montaje.conteo['transiciones']} flash(es) como transición, "
                       f"{montaje.conteo['zooms']} clip(s) con zoom, {montaje.conteo['volumen']} clip(s) con el "
                       f"volumen cambiado" + "".join(f", {c}" for c in montaje.cambios_principal))
        print(f"  Pista {n}: {pista['type']:5s} {nombre}: {len(pista['segments'])} segmento(s){detalle}")
    for frase in montaje.pistas_quitadas:
        print(f"Recorte: {frase}.")
    if montaje.conteo["textos_quitados"]:
        print(f"Textos del borrador quitados: {montaje.conteo['textos_quitados']}")
    if montaje.conteo["color"]:
        print(f"Ajuste de color: {montaje.conteo['color']} clip(s), {montaje.conteo['compensados']} con compensación "
              f"medida")
    print(f"Medios copiados a la copia: {len(montaje.medios) + len(montaje.generados)}")


def crear(args):
    carpeta = carpeta_del_borrador(args.origen)
    nombre = args.nombre.strip()
    if not nombre or "/" in nombre or nombre in (".", ".."):
        raise ErrorCapas("--nombre tiene que ser un nombre de carpeta válido, sin «/».")
    raiz = Path(args.probar).expanduser().resolve() if args.probar else DRAFTS
    destino = raiz / nombre
    if args.probar and (raiz == DATOS_CAPCUT or DATOS_CAPCUT in raiz.parents):
        raise ErrorCapas("--probar no puede apuntar a la carpeta de CapCut: usa una carpeta aparte.")
    if destino.exists() or (DRAFTS / nombre).exists():
        raise ErrorCapas(f"Ya existe un borrador «{nombre}»: no se sobrescribe. Elige otro nombre.")
    if not args.probar and subprocess.run(["pgrep", "-x", "CapCut"], capture_output=True).returncode == 0:
        raise ErrorCapas("CapCut está abierto: ciérralo y vuelve a correr la herramienta (o usa --probar CARPETA).")
    archivo_plan = Path(args.plan).expanduser().resolve()
    plan = leer_plan(archivo_plan)

    proyecto, lineas = lineas_del_borrador(carpeta)
    linea = elegir_linea(lineas, args.linea)
    d = leer_json(linea["json"])
    if d.get("new_version") not in FORMATOS_PROBADOS:
        print(f"Aviso: el borrador tiene el formato {d.get('new_version')}; la herramienta se probó con "
              f"{', '.join(FORMATOS_PROBADOS)}.")
    previos = set(verificar(d)[0])  # lo que el borrador de origen ya traía no es culpa del plan
    montaje = Montaje(d, destino / CARPETA_MEDIOS, archivo_plan.parent).aplicar(plan)
    errores = [p for p in verificar(d)[0] if p not in previos]
    if errores:
        raise ErrorCapas("El resultado no pasó la comprobación y no se escribió nada:\n  " + "\n  ".join(errores))

    raiz.mkdir(parents=True, exist_ok=True)
    try:
        destino.mkdir()  # falla si alguien la creó mientras tanto: nunca se escribe sobre una carpeta ajena
    except FileExistsError:
        raise ErrorCapas(f"Ya existe un borrador «{nombre}»: no se sobrescribe. Elige otro nombre.")
    try:
        escribir_copia(carpeta, destino, proyecto, linea, d, montaje, plan)
        escrito = leer_json(destino / "draft_info.json")
        problemas, faltan = verificar(escrito)
        propios = {str(r) for r in list(montaje.medios.values()) + list(montaje.generados)}
        errores = [p for p in problemas if p not in previos]
        errores += [f"no quedó en la copia el medio «{r}»." for r in propios if not Path(r).is_file()]
        if errores:
            raise ErrorCapas("La copia escrita no pasó la comprobación:\n  " + "\n  ".join(errores))
    except BaseException:
        shutil.rmtree(destino, ignore_errors=True)  # la carpeta la creó esta corrida: no queda a medias
        raise

    print(f"Copia creada: {destino}")
    print(f"Origen (sin modificar): {carpeta} · línea de tiempo «{linea['name']}»")
    resumen(escrito, montaje)
    for aviso in montaje.avisos:
        print(f"Aviso: {aviso}")
    if previos:
        print(f"Aviso: el borrador de origen ya traía {len(previos)} detalle(s) que no son del plan (por ejemplo: "
              f"{sorted(previos)[0]})")
    if faltan:
        print(f"Aviso: el borrador de origen usa {len(faltan)} medio(s) que no están en el disco; CapCut los va a "
              f"mostrar como perdidos (por ejemplo: {faltan[0]}).")
    if args.probar:
        print("Modo de prueba: no se tocó la carpeta de borradores de CapCut. Para dejarla en CapCut, "
              "cierra CapCut y corre lo mismo sin --probar.")
    else:
        print("Abre CapCut: la copia aparece en la lista de proyectos con ese nombre.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 add_help=False, usage="python3 capas_capcut.py --origen BORRADOR "
                                 "(--info [--plan PLAN.json] | --plan PLAN.json --nombre NOMBRE) [--linea LINEA] [--probar CARPETA]")
    ap._optionals.title = "opciones"
    ap.add_argument("-h", "--help", action="help", help="muestra esta ayuda")
    ap.add_argument("--origen", help="nombre del borrador en la carpeta de CapCut, o ruta a su carpeta")
    ap.add_argument("--linea", help="nombre de la línea de tiempo (obligatorio si el borrador tiene varias)")
    ap.add_argument("--info", action="store_true",
                    help="muestra líneas de tiempo, pistas y segmentos con sus tiempos y medios; no escribe nada. "
                         "Con --plan muestra la línea de tiempo FINAL que deja el bloque «principal» del plan")
    ap.add_argument("--plan", help="archivo JSON con las capas que se agregan (ver references/herramientas.md)")
    ap.add_argument("--nombre", help="nombre del borrador nuevo (la copia)")
    ap.add_argument("--probar", metavar="CARPETA",
                    help="escribe la copia completa en CARPETA y no toca la carpeta de borradores de CapCut")
    try:
        args = ap.parse_args(argv)
    except SystemExit as salida:
        if salida.code:
            print("Argumentos no válidos. Usa --help para ver las opciones.", file=sys.stderr)
        raise
    try:
        if not args.origen:
            raise ErrorCapas("Falta --origen (el borrador que ya cortaste).")
        if args.info:
            informar(carpeta_del_borrador(args.origen), args.linea, args.plan)
        elif args.plan and args.nombre:
            crear(args)
        else:
            raise ErrorCapas("Indica --info, o bien --plan y --nombre.")
    except ErrorCapas as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
