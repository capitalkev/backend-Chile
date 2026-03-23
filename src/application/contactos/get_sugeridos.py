from src.domain.interfaces import ContactoInterface


class GetSugeridos:
    def __init__(self, repository: ContactoInterface):
        self.repository = repository

    def execute(self, ruc_cliente, ruc_deudor):
        email = self.repository.get_sugeridos_ruc(ruc_cliente, ruc_deudor)
        return email
