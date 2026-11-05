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
export const money = (v: number | null) =>
  typeof v === "number" ? "¥" + (v / 100).toFixed(2) : "待核实";
