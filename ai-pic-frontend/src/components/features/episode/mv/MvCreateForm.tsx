import type { MvProductionDraft } from "@/utils/api/endpoints";
import { field } from "./MvImportFiles";

export const action =
  "inline-flex min-h-9 items-center justify-center rounded-lg bg-[#8ef0c6] px-4 text-[13px] font-semibold text-[#0b241b] hover:bg-[#acffdd] disabled:opacity-50";
export const secondary =
  "rounded-lg py-2 text-[13px] text-zinc-300 hover:text-white disabled:opacity-50";

export function CostNotice() {
  return (
    <p className="rounded-lg border border-[#fcd89e24] bg-[#ffbc570a] px-3 py-2 text-xs leading-5 text-[#efd4aa]">
      生成或重试可能消耗订阅额度或积分。M Plan 已停用音乐模型。请配置本机 Music
      3 或已有音乐权限。工作室不会自动切换到按量付费的 Key。
    </p>
  );
}

const inputs = [
  ["title", "标题", "为这首歌取个名字", 120, 1],
  ["lyrics", "歌词", "按演唱顺序分行输入，可用空行分隔主歌和副歌", 2800, 7],
  [
    "brief",
    "画面创意",
    "例如，末班电车穿过海边小镇，车窗里的倒影慢慢变成日出。",
    900,
    3,
  ],
  [
    "music_prompt",
    "音乐风格",
    "例如，独立民谣，轻柔女声，木吉他与弦乐，副歌逐渐明亮。",
    900,
    3,
  ],
] as const;

interface FormProps {
  draft: MvProductionDraft;
  update: (draft: MvProductionDraft) => void;
  submit: () => void;
  cancel: () => void;
  disabled: boolean;
  saving: boolean;
  error: string;
}

function Fields({ draft, update }: Pick<FormProps, "draft" | "update">) {
  return (
    <div className="grid min-w-0 gap-3 sm:grid-cols-2">
      {inputs.map(([name, label, placeholder, maxLength, rows]) => {
        const common = {
          name,
          placeholder,
          required: true,
          maxLength,
          "aria-label": label,
          value: draft[name],
          onChange: (
            e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>,
          ) => update({ ...draft, [name]: e.target.value }),
        };
        return (
          <label
            key={name}
            className={rows === 3 ? "min-w-0" : "min-w-0 sm:col-span-2"}
          >
            <span className="mb-1.5 flex items-center justify-between text-[13px] text-zinc-200">
              {label}
              <span
                aria-hidden="true"
                className="text-[11px] text-zinc-400 tabular-nums"
              >
                {draft[name].length} / {maxLength}
              </span>
            </span>
            {rows === 1 ? (
              <input {...common} className={field} />
            ) : (
              <textarea
                {...common}
                rows={rows}
                className={field + " block h-auto! resize-y py-2 leading-6"}
              />
            )}
          </label>
        );
      })}
    </div>
  );
}

export default function MvCreateForm(props: FormProps) {
  const valid = inputs.every(
    ([name, , , max]) =>
      props.draft[name].trim() && props.draft[name].length <= max,
  );
  const ready = valid && !props.disabled;
  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        if (ready) props.submit();
      }}
    >
      <p className="text-[13px] leading-5 text-zinc-400">
        服务端使用 Codex 生成角色、场景和分镜宫格参考图，MiniMax
        生成原创音乐，H3 生成视频。完成后可在新时间轴审片。
      </p>
      <fieldset disabled={props.saving} className="min-w-0">
        <Fields draft={props.draft} update={props.update} />
      </fieldset>
      <CostNotice />
      {props.error && (
        <p role="alert" className="text-sm text-rose-300">
          {props.error}
        </p>
      )}
      <div className="flex items-center justify-end gap-5">
        <button
          type="button"
          disabled={props.saving}
          className={secondary}
          onClick={props.cancel}
        >
          取消
        </button>
        <button type="submit" className={action} disabled={!ready}>
          {props.saving ? "正在提交…" : "确认生成 MV"}
        </button>
      </div>
    </form>
  );
}
