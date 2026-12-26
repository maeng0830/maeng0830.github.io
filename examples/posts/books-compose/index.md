+++
title = "Docker Compose로 개발 환경 맞추기"
slug = "books-compose"
date = 2026-12-10
category = "project"
tags = ["Docker","Docker Compose"]
summary = "책장 앱과 데이터베이스를 한 번에 실행하고, 다시 시작해도 책 목록을 유지하도록 구성했습니다."
cover = "art/books-compose.svg"
post_id = "post-2aa2ecafeced1503b64fb10e5ca6135b"
series = ["작은 책장 만들기"]
series_order = 200
+++

새 환경에서 책장 앱을 실행할 때마다 데이터베이스 주소를 바꾸고 테스트용 책을 다시 등록했습니다. 앱을 켜는 일과 저장한 데이터를 관리하는 일을 따로 살펴봤습니다.

## 앱과 데이터베이스 묶기

두 서비스를 하나의 Compose 파일에 담았습니다. 아래는 예제 프로젝트의 구성입니다. 앱 이미지는 로컬에 준비돼 있고 데이터베이스 비밀번호는 실행 환경에서 받습니다.

```yaml
services:
  app:
    image: bookshelf:local
    environment:
      DB_HOST: db
      DB_PASSWORD: ${DB_PASSWORD:?required}
  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: ${DB_PASSWORD:?required}
    volumes:
      - books:/var/lib/postgresql/data

volumes:
  books:
```

앱이 사용할 주소는 서비스 이름인 `db`로 정했습니다. 데이터베이스가 준비되는 동안 앱에서는 연결을 잠시 기다렸다가 다시 시도합니다.

## 재실행 결과 확인하기

테스트용 책을 한 권 등록하고 컨테이너를 다시 만들었습니다. 같은 이름의 볼륨을 연결한 상태에서 다시 조회하니 등록했던 제목이 보였습니다.

저장 공간을 선택한 이유는 [볼륨과 바인드 마운트의 차이](/posts/docker-storage/)에서 비교할 수 있습니다.
