import type { NormalizedScene } from "@/utils/api/types";
import type { SceneNode } from "../SceneStructurePanel";

import { toSceneNumber, type ScriptScene } from "@/hooks/scriptDetailUtils";
export {
  toSceneNumber,
  normalizeScenes,
  normalizeDialogues,
  normalizeDirections,
  type ScriptScene,
  type ScriptDialogue,
  type ScriptDirection,
} from "@/hooks/scriptDetailUtils";
export const sceneNodesFromNormalizedScenes = (
  scenes: NormalizedScene[],
): SceneNode[] =>
  scenes.map((scene) => ({
    id: scene.id,
    scene_number: scene.scene_number,
    slug_line: scene.slug_line,
    location: scene.location ?? undefined,
    time_of_day: scene.time_of_day ?? undefined,
    status: scene.status,
    beats: [],
    shots: [],
  }));

export const sceneViewsFromNodes = (scenes: SceneNode[]): ScriptScene[] =>
  scenes.map((scene, index) => ({
    scene_number: toSceneNumber(scene.scene_number) ?? index + 1,
    location: scene.location,
    time: scene.time_of_day,
    description:
      scene.slug_line || scene.status || `场景 ${scene.scene_number}`,
  }));
