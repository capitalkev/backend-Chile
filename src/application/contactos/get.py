from src.domain.interfaces import ContactoInterface


class GetContactos:
    def __init__(self, repository: ContactoInterface):
        self.repository = repository

    def execute(self, rut_receptor):
        contactos = self.repository.get_contacto_ruc(rut_receptor)

        return contactos
