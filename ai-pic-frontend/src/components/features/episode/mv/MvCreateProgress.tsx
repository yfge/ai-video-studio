import MvDirection from "./MvDirection";
import type { MvProduction } from "@/utils/api/endpoints";
import { action, CostNotice, secondary } from "./MvCreateForm";
import type { MvCreateState } from "./MvCreateTask";

const labels = {
  pending: "正在排队",
  processing: "生成中",
  failed: "生成失败",
  cancelled: "已取消",
  completed: "生成完成",
};

export function progressLabel(task: MvProduction) {
  const count =
    task.total_shots > 0
      ? ` · ${task.completed_shots}/${task.total_shots} 镜`
      : "";
  return labels[task.status] + count;
}

function Status({ task }: { task: MvProduction }) {
  return (
    <div className="space-y-3">
      <div role="status" className="space-y-1.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-medium text-[#9eefd1]">
            {progressLabel(task)}
          </span>
          <span className="text-xs text-zinc-400">任务 #{task.task_id}</span>
        </div>
        {task.total_shots > 0 && (
          <progress
            aria-label="已生成镜头"
            className="block h-1.5 w-full accent-[#8ef0c6]"
            value={task.completed_shots}
            max={task.total_shots}
          />
        )}
        <p className="text-sm leading-6 text-zinc-300">{task.step}</p>
      </div>
      {task.error && (
        <p role="alert" className="text-sm text-rose-300">
          {task.error}
        </p>
      )}
    </div>
  );
}

interface Props {
  state: MvCreateState;
  current?: number;
  compose: () => void;
  close: () => void;
}

export default function MvCreateProgress({
  state,
  current,
  compose,
  close,
}: Props) {
  const {
    task,
    active,
    opening,
    openError,
    writeError,
    request,
    openResult,
    submit,
    syncError,
  } = state;
  if (!task) return null;
  const saving = request === "saving";
  const disabled = request !== "idle" || opening || !!syncError;
  const completed = task.status === "completed";
  const selected = task.timeline_id === current;
  return (
    <div className="space-y-4">
      <Status task={task} />
      {active ? (
        <p className="text-xs text-zinc-400">
          关闭窗口后仍会继续生成，可随时回来查看进度。
        </p>
      ) : (
        !completed && <CostNotice />
      )}
      {(openError || writeError) && (
        <p role="alert" className="text-sm text-rose-300">
          {openError || writeError}
        </p>
      )}
      <div className="flex flex-wrap items-center justify-end gap-x-5 gap-y-2">
        {!active && (
          <button
            type="button"
            className={secondary}
            onClick={compose}
            disabled={disabled}
          >
            新建 MV
          </button>
        )}
        {active || (selected && completed) ? (
          <button type="button" className={action} onClick={close}>
            {active ? "后台生成" : "返回工作区"}
          </button>
        ) : completed ? (
          <button
            type="button"
            className={action}
            onClick={openResult}
            disabled={!task.timeline_id || disabled}
          >
            {opening ? "正在打开…" : "打开时间轴"}
          </button>
        ) : (
          <button
            type="button"
            className={action}
            onClick={() => void submit()}
            disabled={disabled}
          >
            {saving ? "正在提交…" : "重试生成"}
          </button>
        )}
      </div>
      <MvDirection key={task.task_id} task={task} />
    </div>
  );
}
