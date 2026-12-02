import tkinter as tk

PROBLEM = """4장의 에이스와 1장의 조커를 뒤집어서
나열해 두었다. 다음의 힌트를 참고하여
카드의 배열을 맞혀 보아라.
1 클로버는 하트의 바로 오른쪽에 있다.
2 다이아몬드와 조커는
  스페이드의 옆에 있지 않다.
3 조커와 다이아몬드는
  클로버의 옆에 있지 않다.
4 다이아몬드와 스페이드는
  하트의 옆에 있지 않다."""

CARDS = ["스페이드", "하트", "클로버", "다이아몬드", "조커"]


def adjacent(order, a, b):
    return abs(order.index(a) - order.index(b)) == 1


def check(order):
    if order.index("클로버") != order.index("하트") + 1:
        return False
    if adjacent(order, "다이아몬드", "스페이드") or adjacent(order, "조커", "스페이드"):
        return False
    if adjacent(order, "조커", "클로버") or adjacent(order, "다이아몬드", "클로버"):
        return False
    if adjacent(order, "다이아몬드", "하트") or adjacent(order, "스페이드", "하트"):
        return False
    return True


root = tk.Tk()
root.title("카드 배열 퀴즈")
root.geometry("460x560")

selected = []

tk.Label(root, text=PROBLEM, font=("맑은 고딕", 12), justify="left").pack(pady=10)

slot_label = tk.Label(root, text="선택한 순서: (없음)", font=("맑은 고딕", 12))
slot_label.pack(pady=5)

result_label = tk.Label(root, text="", font=("맑은 고딕", 20, "bold"))
result_label.pack(pady=10)


def update_slots():
    text = " → ".join(selected) if selected else "(없음)"
    slot_label.config(text="선택한 순서: " + text)


def pick(name):
    if name in selected or len(selected) >= 5:
        return
    selected.append(name)
    result_label.config(text="")
    update_slots()


def decide():
    if len(selected) < 5:
        result_label.config(text="카드를 5장 모두 고르세요", fg="gray")
        return
    if check(selected):
        result_label.config(text="정답!", fg="blue")
    else:
        result_label.config(text="오답", fg="red")


def reset():
    selected.clear()
    result_label.config(text="")
    update_slots()


card_frame = tk.Frame(root)
card_frame.pack(pady=10)
for c in CARDS:
    tk.Button(card_frame, text=c, width=8, height=2,
              command=lambda n=c: pick(n)).pack(side="left", padx=3)

btn_frame = tk.Frame(root)
btn_frame.pack(pady=10)
tk.Button(btn_frame, text="결정", width=10, height=2, command=decide).pack(side="left", padx=5)
tk.Button(btn_frame, text="다시 하기", width=10, height=2, command=reset).pack(side="left", padx=5)

root.mainloop()
