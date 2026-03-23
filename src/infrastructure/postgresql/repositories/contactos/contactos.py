from sqlalchemy.orm import Session
from sqlalchemy import text
from src.domain.interfaces import ContactoInterface


class ContactosRepository(ContactoInterface):
    """Implementación del repositorio usando SQLAlchemy"""

    def __init__(self, db: Session):
        self.db = db

    def get_contacto_ruc(self, rut_receptor):
        """
        Obtiene los contactos asociados a un receptor específico.
        """
        sql = """
            SELECT DISTINCT LOWER(email) as email FROM contactos
            WHERE rut = :rut_receptor
        """
        params = {"rut_receptor": rut_receptor}
        result = self.db.execute(text(sql), params)
        return [dict(row._mapping) for row in result]

    def get_sugeridos_ruc(self, rut_receptor, rut_deudor):
        """
        Obtiene los emails filtrados para un cliente y deudor específicos.
        """
        sql = """
            SELECT email FROM db_filtrado
            WHERE ruc_cliente = :ruc_cliente AND ruc_deudor = :ruc_deudor
            EXCEPT
            SELECT DISTINCT email FROM contactos
            WHERE rut = :ruc_deudor
        """
        params = {
            "ruc_cliente": rut_receptor,
            "ruc_deudor": rut_deudor,
        }
        result = self.db.execute(text(sql), params)
        return [dict(row._mapping) for row in result]

    def add_contactos_ruc(self, ruc_cliente: int, ruc_deudor: int, emails: list): #revisar si se puede mejorar la consulta sql
        sql = """
            INSERT INTO db_filtrado (ruc_cliente, ruc_deudor, email)
            SELECT :ruc_cliente, :ruc_deudor, e
            FROM unnest(CAST(:emails AS TEXT[])) AS e
            ON CONFLICT (ruc_cliente, ruc_deudor, email) DO NOTHING
            RETURNING email;
        """
        
        params = {
            "ruc_cliente": ruc_cliente,
            "ruc_deudor": ruc_deudor,
            "emails": emails
        }
        
        try:
            result = self.db.execute(text(sql), params)
            self.db.commit()
            return [row[0] for row in result.fetchall()]
        except Exception as e:
            self.db.rollback()
            print(f"Error en la base de datos: {e}")
            raise e

    def delete_contactos_ruc(self, ruc_cliente: int, ruc_deudor: int, emails: list):
        """
        Elimina múltiples correos usando CAST para evitar errores de sintaxis con SQLAlchemy.
        """
        sql = """
            DELETE FROM db_filtrado
            WHERE ruc_cliente = :ruc_cliente 
            AND ruc_deudor = :ruc_deudor 
            AND email = ANY(CAST(:emails AS TEXT[]))
            RETURNING email;
        """
        
        params = {
            "ruc_cliente": ruc_cliente,
            "ruc_deudor": ruc_deudor,
            "emails": emails
        }
        
        try:
            result = self.db.execute(text(sql), params)
            self.db.commit()
            return [row[0] for row in result.fetchall()]
        except Exception as e:
            self.db.rollback()
            raise e