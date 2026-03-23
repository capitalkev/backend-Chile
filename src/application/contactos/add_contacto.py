from src.domain.interfaces import ContactoInterface


class AddContacto:
    def __init__(self, repository: ContactoInterface):
        self.repository = repository

    def execute(self, ruc_cliente, ruc_deudor, emails):
        status = self.repository.add_contactos_ruc(ruc_cliente, ruc_deudor, emails)
        return status
