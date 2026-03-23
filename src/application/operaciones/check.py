from src.domain.interfaces import OperacionInterface

class CheckOperacion:
    def __init__(self, repository: OperacionInterface):
        self.repository = repository

    def execute(self, operacion_id: str) -> dict:
        """
        Verifica el estado de una operación específica.

        Args:
            operacion_id: ID de la operación a verificar

        Returns:
            Diccionario con el estado actual de la operación
        """
        result = self.repository.check_operacion(operacion_id)
        return {"estado": result}