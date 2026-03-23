from src.domain.interfaces import ContactoInterface


class DeleteContacto:
    def __init__(self, repository: ContactoInterface):
        self.repository = repository

    def execute(self, ruc_cliente, ruc_deudor, email):
        email = self.repository.delete_contactos_ruc(ruc_cliente, ruc_deudor, email)
        return email
