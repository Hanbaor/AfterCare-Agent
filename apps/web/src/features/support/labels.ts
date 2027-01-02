import type { Tone } from "../../ui/StatusTag";

export const serviceLabels: Record<string, string> = {
  GENERAL: "人工咨询",
  ORDER: "订单问题",
  DELIVERY: "配送咨询",
  EXCHANGE: "换货咨询",
  REPAIR: "维修咨询",
  INVOICE: "发票咨询",
  COMPLAINT: "投诉反馈",
  RETURN_REVIEW: "退货人工核查",
};
export const ticketStates: Record<string, string> = {
  OPEN: "等待受理",
  IN_PROGRESS: "客服处理中",
  IN_REVIEW: "退货核查中",
  RESOLVED: "处理已结束",
};
export const ticketTones: Record<string, Tone> = {
  OPEN: "warning",
  IN_PROGRESS: "warning",
  IN_REVIEW: "warning",
  RESOLVED: "success",
};
export const serviceIcons: Record<string, string> = {
  GENERAL: "help",
  ORDER: "orders",
  DELIVERY: "pickup",
  EXCHANGE: "return",
  REPAIR: "repair",
  INVOICE: "orders",
  COMPLAINT: "message",
};
export const serviceTips: Record<string, string> = {
  GENERAL: "告诉我们你遇到的情况，客服会在这里继续回复。",
  ORDER: "说明哪笔订单、哪件商品，以及需要协助的事项。",
  DELIVERY: "描述配送或领取问题。客服会核对情况；当前没有实时快递轨迹。",
  EXCHANGE: "请说明商品问题、想更换的规格和商品使用情况。客服核实条件后回复。",
  REPAIR: "请描述故障现象、出现时间及已经尝试的排查步骤。",
  INVOICE: "先说明开票问题与关联订单，客服会核实可办理方式。",
  COMPLAINT: "请说明事情经过、发生时间和你希望得到的处理结果。",
};
export const formatTime = (value: string) =>
  new Date(value).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
