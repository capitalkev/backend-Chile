from src.domain.interfaces import OperacionInterface


class ListarOperaciones:
    def __init__(self, repository: OperacionInterface):
        self.repository = repository

    def execute(self) -> list[dict]:
        operaciones = self.repository.listar()

        resultado = []
        for op in operaciones:
            data = op.model_dump()
            resultado.append(data)

        return {"operaciones": resultado}
