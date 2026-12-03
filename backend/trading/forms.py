"""T-011 HTML form(가상 매수 입력).

입력 검증만 담당하고, 유효한 값은 기존 orders.create_order 서비스에 그대로 넘긴다.
주문 계산·현금 예약·체결·외부 수집은 하지 않는다.
"""

from django import forms


class VirtualBuyOrderForm(forms.Form):
    ticker = forms.RegexField(
        regex=r"^\d{6}$",
        label="종목 코드",
        error_messages={
            "required": "종목 코드를 입력하세요.",
            "invalid": "종목 코드는 숫자 6자리여야 합니다.",
        },
    )
    quantity = forms.IntegerField(
        min_value=1,
        label="수량",
        error_messages={
            "required": "수량을 입력하세요.",
            "invalid": "수량은 양의 정수여야 합니다.",
            "min_value": "수량은 1 이상의 정수여야 합니다.",
        },
    )
    decision_trade_date = forms.DateField(
        input_formats=["%Y-%m-%d"],
        label="결정 거래일",
        error_messages={
            "required": "결정 거래일을 입력하세요.",
            "invalid": "결정 거래일은 ISO 날짜(YYYY-MM-DD)여야 합니다.",
        },
    )
