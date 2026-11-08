import { Button } from "../ui/Button";
import { Field, inputClass, selectClass } from "../ui/Field";

export function LoginForm({
  busy,
  error,
  defaultShop,
  showExperience,
  onExperience,
  onLogin,
}: {
  busy: boolean;
  error: string;
  defaultShop: string;
  showExperience: boolean;
  onExperience: () => void;
  onLogin: (values: Record<string, FormDataEntryValue>) => void;
}) {
  return (
    <form
      className="space-y-4 p-5 md:p-6"
      onSubmit={(e) => {
        e.preventDefault();
        onLogin(Object.fromEntries(new FormData(e.currentTarget)));
      }}
    >
      <div>
        <h2 className="text-card">登录账号</h2>
        <small className="text-sm text-ink-muted">拾物会员</small>
      </div>
      {showExperience && (
        <div className="experience-entry rounded-md bg-canvas p-3">
          <Button variant="secondary" className="w-full" disabled={busy} onClick={onExperience}>
            一键体验商城 →
          </Button>
          <small className="mt-2 block text-center text-xs text-ink-muted">
            创建独立体验会员，购物车与订单只属于本次账号。
          </small>
        </div>
      )}
      <Field label="账号">
        <input className={inputClass} name="name" required autoComplete="username" />
      </Field>
      <Field label="密码">
        <input
          className={inputClass}
          name="password"
          type="password"
          required
          autoComplete="current-password"
        />
      </Field>
      <Field label="商店">
        <select className={selectClass} name="shop" key={defaultShop} defaultValue={defaultShop}>
          <option value="mall">演示商城 · mall</option>
          <option value="reference">独立参考商店</option>
        </select>
      </Field>
      <Button type="submit" className="w-full" disabled={busy}>
        登录
      </Button>
      {error && (
        <p role="alert" className="rounded-md bg-danger-soft px-3 py-2 text-sm text-danger">
          {error}
        </p>
      )}
    </form>
  );
}
