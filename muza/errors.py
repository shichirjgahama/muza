from __future__ import annotations


class MuzaError(Exception):

    user_message = "Ошибка приложения"

    def __init__(self, message: str | None = None, *, detail: object = None) -> None:
        self.detail = detail
        self.message = str(message) if message else self.user_message
        super().__init__(self.message)

    def user_text(self) -> str:

        return self.message


class ValidationError(MuzaError):

    user_message = "Проверьте введённые данные"


class NotFoundError(MuzaError):

    user_message = "Запрошенный объект не найден"


class AccessError(MuzaError):

    user_message = "Недостаточно прав для выполнения операции"


class StorageError(MuzaError):

    user_message = "Ошибка доступа к данным"


class ProviderError(MuzaError):

    user_message = "Ошибка источника музыки"
