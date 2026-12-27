from app.modules.auth.models import RoleUtilisateur, Utilisateur
from app.modules.auth.schemas import (
    RegisterClientRequest,
    RegisterLivreurRequest,
    UtilisateurRead,
)
from app.modules.clients.models import ClientExpediteur
from app.modules.livreurs.models import Livreur


def to_client_entity(payload: RegisterClientRequest) -> ClientExpediteur:
    """Convertit une demande d'inscription en entité ClientExpediteur."""
    return ClientExpediteur(
        nom=payload.nom,
        prenom=payload.prenom,
        email=payload.email,
        telephone=payload.telephone,
        adresse=payload.adresse,
    )


def to_livreur_entity(payload: RegisterLivreurRequest) -> Livreur:
    """Convertit une demande de création livreur en entité Livreur."""
    return Livreur(
        nom=payload.nom,
        prenom=payload.prenom,
        email=payload.email,
        telephone=payload.telephone,
        adresse=payload.adresse,
        vehicule=payload.vehicule,
        zone_id=payload.zone_id,
    )


def to_user_entity(
    *,
    email: str,
    hashed_password: str,
    role: RoleUtilisateur,
    client_id: int | None = None,
    livreur_id: int | None = None,
    actif: bool = True,
) -> Utilisateur:
    """Construit une entité Utilisateur prête à être persistée."""
    return Utilisateur(
        email=email,
        hashed_password=hashed_password,
        role=role,
        actif=actif,
        client_id=client_id,
        livreur_id=livreur_id,
    )


def to_read(user: Utilisateur) -> UtilisateurRead:
    """Convertit une entité Utilisateur en schéma UtilisateurRead."""
    return UtilisateurRead(
        id=user.id,
        email=user.email,
        role=user.role,
        actif=user.actif,
        client_id=user.client_id,
        livreur_id=user.livreur_id,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )
