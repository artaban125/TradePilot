"""처리 오류. code는 화면 오류(S4) 종류와 1:1 (frontend/src/api/client.js ERROR_MAP)."""


class PipelineError(Exception):
    CODES = {
        "ERR_UNSUPPORTED_FILE": "지원하지 않는 파일 형식",
        "ERR_TOO_LARGE": "용량 초과",
        "ERR_EMPTY": "빈 파일",
        "ERR_FILE_BROKEN": "파일을 열 수 없음 (손상·암호)",
        "ERR_MULTI_PAGE": "2페이지 이상",
        "ERR_UNREADABLE": "글자를 읽지 못함",
        "ERR_UNSUPPORTED_DOC": "송장·발주서가 아님",
        "ERR_TIMEOUT": "처리 시간 초과",
        "ERR_INTERNAL": "서버 오류",
    }

    def __init__(self, code: str, detail: str = "", extra: dict | None = None):
        super().__init__(f"{code}: {detail}")
        self.code = code if code in self.CODES else "ERR_INTERNAL"
        self.detail = detail
        self.extra = extra or {}
