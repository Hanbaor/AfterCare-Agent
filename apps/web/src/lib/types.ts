export type Row = Record<string, any>;
export type Me = {
  owner: string;
  role: string;
  shop: string;
  csrf: string;
  context_tag: string;
  bound: string[];
  model_ready: boolean;
};
export type ApiOptions = { method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE"; body?: unknown };
export type Api = (path: string, body?: unknown) => Promise<any>;
export type Enquiry = {
  name: string;
  sku?: string;
  variantLabel?: string;
  order?: string;
  item?: string;
  productId?: number;
};
export type Contact = (context?: Enquiry) => void;
const fmt = new Intl.NumberFormat("zh-CN", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
export const money = (v: number | null) =>
  typeof v === "number" ? "¥" + fmt.format(v / 100) : "待核实";
export const dateText = (date?: string) =>
  date
    ? new Date(date).toLocaleString("zh-CN", {
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "";
