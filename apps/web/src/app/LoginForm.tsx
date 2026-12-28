import { useState } from "react";
import { Button } from "../ui/Button";
import { Field, inputClass } from "../ui/Field";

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
        <h2 className="text-card">{register ? "注册 CC Shop 会员" : "登录 CC Shop"}</h2>
        <small className="text-sm text-ink-muted">
          {register
            ? "创建会员账号后，可保存购物车、追踪门店调校进度与办理售后。"
            : "支持买家会员、入驻乐器行与平台管理员登录。"}
        </small>
      </div>
      {showExperience && !register && (
        <div className="experience-entry rounded-md bg-canvas p-3">
          <Button variant="secondary" className="w-full" disabled={busy} onClick={onExperience}>
            快速访客体验 →
          </Button>
          <small className="mt-2 block text-center text-xs text-ink-muted">
            一键生成独立访客账号，体验完整加购与下单流程。
          </small>
        </div>
      )}
      <Field label="账号">
        <input
          className={inputClass}
          name="name"
          required
          autoComplete="username"
          pattern={register ? "[a-z0-9_\\-]{4,40}" : undefined}
          placeholder={register ? "4–40 位小写字母、数字、下划线或连字符" : "请输入您的登录账号"}
        />
      </Field>
      <Field label="密码">
        <input
          className={inputClass}
          name="password"
          type="password"
          required
          minLength={register ? 12 : undefined}
          maxLength={register ? 128 : 256}
          placeholder={register ? "请设置至少 12 位安全密码" : "请输入登录密码"}
          autoComplete={register ? "new-password" : "current-password"}
        />
      </Field>
      {!register && <input type="hidden" name="shop" value={defaultShop || "mall"} />}
      <Button type="submit" className="w-full" disabled={busy}>
        {register ? "注册并登录" : "立即登录"}
      </Button>
      {error && (
        <p role="alert" className="rounded-md bg-danger-soft px-3 py-2 text-sm text-danger">
          {error}
        </p>
      )}
      {allowRegistration && (
        <div className="flex items-center justify-between gap-2 border-t border-hairline-soft pt-3">
          <Button
            className="flex-1"
            size="sm"
            variant="ghost"
            disabled={busy}
            onClick={() => setRegistering(!register)}
          >
            {register ? "已有账号？去登录" : "没有账号？免费注册"}
          </Button>
          <a href="/merchant" className="text-xs text-ink-muted hover:text-ink">
            乐器行入驻 →
          </a>
        </div>
      )}
    </form>
  );
}
