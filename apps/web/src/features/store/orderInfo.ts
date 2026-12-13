export type OrderLine = {
  order_item_ref: string;
  product_id: number | null;
  title: string;
  sku: string;
  variant_label: string;
  quantity: number;
  amount_cents: number | null;
  image_url?: string | null;
};

export type OrderSection = {
  store_id: string | null;
  store_name: string;
  ready: boolean;
  ready_at: string | null;
  buyer_note: string | null;
  items: OrderLine[];
};

export type OrderInfo = {
  order_ref: string;
  order_sn: string;
  raw_status: number;
  create_time: string | null;
  receive_time: string | null;
  paid_cents?: number | null;
  delivery_company: string | null;
  pickup: boolean;
  pickup_ready: boolean;
  can_prepare?: boolean;
  sections: OrderSection[];
};

export const orderState = ["待付款", "待发货", "已发货", "已完成", "已关闭", "无效订单"];

export function pickupState(status: number, ready: boolean) {
  return status === 3 ? "已提货" : ready ? "待自提" : "调校备货中";
}
