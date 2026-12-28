"""Capabilities of this deployment, not promises copied from another retailer."""


def options(shop):
    services = [
        {
            "code": "orders",
            "label": "订单与履约状态",
            "mode": "self_service",
            "example": "帮我查一下订单状态",
        },
        {
            "code": "returns",
            "label": "退货申请与进度",
            "mode": "confirmation",
            "example": "我想退货",
        },
        {
            "code": "repair",
            "label": "换货与维修咨询",
            "mode": "staff_case",
            "example": "维修咨询怎么申请？",
        },
        {
            "code": "invoice",
            "label": "发票咨询",
            "mode": "staff_case",
            "example": "发票咨询怎么申请？",
        },
        {
            "code": "complaint",
            "label": "投诉与问题反馈",
            "mode": "staff_case",
            "example": "我要登记投诉",
        },
        {
            "code": "human",
            "label": "人工接手与补充说明",
            "mode": "staff_case",
            "example": "请转人工客服",
        },
    ]
    if shop == "mall":
        services = [
            {
                "code": "products",
                "label": "商品选购与库存",
                "mode": "self_service",
                "example": "推荐 5000 元以内的电吉他或录音接口",
            },
            {
                "code": "compare",
                "label": "商品规格对比",
                "mode": "self_service",
                "example": "我想对比两件商品",
            },
            {
                "code": "cart",
                "label": "购物车增删与数量",
                "mode": "confirmation",
                "example": "购物车里有什么，一共多少钱？",
            },
            {
                "code": "pickup_map",
                "label": "自提门店高德路线与配送测距/湿度",
                "mode": "self_service",
                "example": "从上海静安寺去木鸣吉他工坊自提坐地铁怎么走？",
            },
        ] + services
    return {
        "services": services,
        "unavailable": [
            "真实在线支付与退款打款",
            "优惠券核销和自动价保",
            "自动开具发票、维修或换货履约",
            "自动取消订单、修改收货地址和维修排期",
        ],
        "note": "人工服务单可受理和跟进；是否完成履约须以实际处理结果为准。",
    }
