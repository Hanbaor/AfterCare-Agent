import { useState } from "react";
import { Button } from "../ui/Button";
import { Field, inputClass, selectClass } from "../ui/Field";

export function LoginForm({
  busy,
  error,
  defaultShop,
  showExperience,
  allowRegistration,
  onExperience,
  onLogin,
}: {
  busy: boolean;
  error: string;
  defaultShop: string;
  showExperience: boolean;
  allowRegistration: boolean;
  onExperience: () => void;
  onLogin: (values: Record<string, FormDataEntryValue>, register: boolean) => void;
}) {
  const [registering, setRegistering] = useState(false);
  const register = registering && allowRegistration;
  return (
    <form
      key={register ? "register" : "login"}
      className="space-y-4 p-5 md:p-6"
      onSubmit={(e) => {
        e.preventDefault();
        onLogin(Object.fromEntries(new FormData(e.currentTarget)), register);
      }}
    >
      <div>
        <h2 className="text-card">{register ? "注册拾物会员" : "登录账号"}</h2>
        <small className="text-sm text-ink-muted">
          {register ? "注册后可随时登录查看购物车、订单和售后记录。" : "拾物会员"}
        </small>
      </div>
      {showExperience && !register && (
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
        <input className={inputClass} name="name" required autoComplete="username"
          pattern={register ? "[a-z0-9_\\-]{4,40}" : undefined}
          placeholder={register ? "4–40 位小写字母、数字、下划线或连字符" : undefined} />
      </Field>
      <Field label="密码">
        <input
          className={inputClass}
          name="password"
          type="password"
          required
          minLength={register ? 12 : undefined}
          maxLength={register ? 128 : 256}
          placeholder={register ? "至少 12 位" : undefined}
          autoComplete={register ? "new-password" : "current-password"}
        />
      </Field>
      {!register && <Field label="商店">
        <select className={selectClass} name="shop" key={defaultShop} defaultValue={defaultShop}>
          <option value="mall">演示商城 · mall</option>
          <option value="reference">独立参考商店</option>
        </select>
      </Field>}
      <Button type="submit" className="w-full" disabled={busy}>
        {register ? "注册并登录" : "登录"}
      </Button>
      {error && (
        <p role="alert" className="rounded-md bg-danger-soft px-3 py-2 text-sm text-danger">
          {error}
        </p>
      )}
      {allowRegistration && (
        <Button className="w-full" size="sm" variant="ghost" disabled={busy}
          onClick={() => setRegistering(!register)}>
          {register ? "已有账号，去登录" : "注册会员"}
        </Button>
      )}
    </form>
  );
}
