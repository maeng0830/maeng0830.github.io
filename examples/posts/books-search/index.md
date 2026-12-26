+++
title = "검색어의 띄어쓰기가 달라도 같은 책 찾기"
slug = "books-search"
date = 2026-12-18
category = "project"
tags = ["Python","검색"]
summary = "책 제목은 원래 표기대로 보여 주면서 검색할 때만 공백을 정리하도록 바꿨습니다."
cover = "art/books-search.svg"
post_id = "post-129e8457d3a63db0fef8195f252bd65b"
series = ["작은 책장 만들기"]
series_order = 150
+++

책장에 ‘작은 습관’을 등록하고 ‘작은습관’을 검색했더니 결과가 비었습니다. 글자는 모두 같아도 중간의 공백 때문에 두 문자열이 달랐습니다.

## 화면에 보여 줄 제목은 유지하기

저장할 때 공백을 지우면 검색은 쉬워집니다. 그러면 책장에서도 ‘작은습관’으로 보여서 원래 제목을 확인하기가 어려워집니다. 그래서 검색하는 순간에만 두 값을 같은 방식으로 바꾸기로 했습니다.

## 비교할 때만 공백 정리하기

```mermaid
flowchart LR
  A["등록한 제목: 작은 습관"] --> B["공백 제거 후 비교"]
  C["검색어: 작은습관"] --> B
  B -->|일치| D["원래 제목 표시: 작은 습관"]:::accent
```

```python
def search_key(text):
    return "".join(text.split())

books = ["작은 습관", "오늘의 산책"]
query = search_key("작은습관")
matches = [book for book in books if query and query in search_key(book)]
print(matches)
```

실행 결과는 `['작은 습관']`입니다. 비교할 때는 공백이 사라졌지만 목록에는 처음에 저장한 제목이 남아 있습니다.

## 빈 검색어 처리하기

공백만 입력하면 비교에 쓸 문자열도 비어 버립니다. 예제에서 `query and` 조건을 둔 이유입니다. 이 경우 앱에서는 검색 결과 대신 검색어를 입력해 달라는 문구를 보여 줍니다.

공백을 지우면 뜻이 달라지는 제목도 있으므로 검색 결과를 합치지는 않았습니다. 일치한 책을 모두 보여 주고 마지막 선택은 독자에게 맡겼습니다.
