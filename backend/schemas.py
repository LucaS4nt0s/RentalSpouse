from datetime import date, datetime, time, timezone
import enum
import re
from typing import Any, Generic, List, Optional, TypeVar, Union

from pydantic import BaseModel, ConfigDict, EmailStr, Field, computed_field, field_validator, model_validator

# Conjunto de Unidades Federativas válidas do Brasil
UFS_VALIDAS = {
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA",
    "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN",
    "RS", "RO", "RR", "SC", "SP", "SE", "TO"
}

# Regex rigoroso para e-mail: impede pontos consecutivos, ponto final no domínio ou no nome, e exige TLD >= 2 letras
EMAIL_REGEX = re.compile(
    r"^(?!.*\.\.)[a-zA-Z0-9_+-]+(?:\.[a-zA-Z0-9_+-]+)*@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*\.[a-zA-Z]{2,}$"
)


# ---------------------------------------------------------------------------
# Schemas de Status
# ---------------------------------------------------------------------------


class StatusBase(BaseModel):
    """Campos compartilhados entre criação e leitura."""

    message: str


class StatusCreate(StatusBase):
    """Schema para criação de um registro Status."""

    pass


class StatusRead(StatusBase):
    """Schema para leitura/resposta de um registro Status."""

    id: int

    model_config = {"from_attributes": True}


# ============================================================================
# Schemas de Administrador e Autenticação
# ============================================================================


class UserBase(BaseModel):
    """Campos base de um Usuário."""

    name: str = Field(..., min_length=2, max_length=255, description="Nome completo do usuário")
    email: EmailStr = Field(..., description="E-mail do usuário")


def mascarar_cpf_leitura(cpf: Optional[str]) -> Optional[str]:
    """Formata e mascara parcialmente o CPF para exibição segura em Minha Conta (***.456.789-**)."""
    if not cpf:
        return None
    digitos = "".join(filter(str.isdigit, str(cpf)))
    if len(digitos) != 11:
        return "***.***.***-**"
    return f"***.{digitos[3:6]}.{digitos[6:9]}-**"



class UserRead(UserBase):
    """Schema de resposta para exibição de dados do usuário e perfil completo (Minha Conta)."""

    id: Optional[int] = None
    role: str
    is_active: bool
    email_verificado: bool = True
    created_at: Optional[datetime] = None

    # Campos de Cliente (quando role == "client")
    cpf: Optional[str] = None
    data_nascimento: Optional[date] = None
    cep: Optional[str] = None
    logradouro: Optional[str] = None
    numero: Optional[str] = None
    complemento: Optional[str] = None
    bairro: Optional[str] = None
    cidade: Optional[str] = None
    estado: Optional[str] = None
    endereco: Optional[Any] = None

    # Campos de Profissional (quando role == "professional")
    phone: Optional[str] = None
    bio: Optional[str] = None
    service_radius_km: Optional[float] = None
    specialties: Optional[List[str]] = None
    city: Optional[str] = None
    state: Optional[str] = None
    approval_status: Optional[str] = None

    @computed_field
    @property
    def nome(self) -> str:
        return self.name

    @computed_field
    @property
    def tipo(self) -> str:
        role_map = {
            "client": "cliente",
            "professional": "profissional",
            "admin": "admin",
        }
        return role_map.get(self.role, self.role)

    model_config = {"from_attributes": True}


class ContaUpdateRequest(BaseModel):
    """Schema para atualização de dados cadastrais, preferências e senha na página Minha Conta (#94)."""

    name: Optional[str] = Field(None, max_length=255, description="Nome completo")
    data_nascimento: Optional[date] = None

    # Endereço do cliente
    cep: Optional[str] = Field(None, max_length=9)
    logradouro: Optional[str] = Field(None, max_length=255)
    numero: Optional[str] = Field(None, max_length=50)
    complemento: Optional[str] = Field(None, max_length=255)
    bairro: Optional[str] = Field(None, max_length=100)
    cidade: Optional[str] = Field(None, max_length=100)
    estado: Optional[str] = Field(None, min_length=2, max_length=2)

    # Dados do profissional
    phone: Optional[str] = Field(None, max_length=20)
    bio: Optional[str] = Field(None, max_length=2000)
    service_radius_km: Optional[float] = Field(None, ge=1.0, le=100.0)
    specialties: Optional[List[str]] = None
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, min_length=2, max_length=2)
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0)

    # Alteração opcional de senha
    senha_atual: Optional[str] = Field(None, max_length=128)
    nova_senha: Optional[str] = Field(None, max_length=128)
    confirmar_nova_senha: Optional[str] = Field(None, max_length=128)

    @model_validator(mode="before")
    @classmethod
    def normalizar_aliases(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        payload = dict(data)
        if "name" not in payload and "nome" in payload:
            payload["name"] = payload["nome"]
        if "phone" not in payload and "telefone" in payload:
            payload["phone"] = payload["telefone"]
        if "specialties" not in payload and "especialidades" in payload:
            payload["specialties"] = payload["especialidades"]
        if "service_radius_km" not in payload and "raio_atendimento_km" in payload:
            payload["service_radius_km"] = payload["raio_atendimento_km"]
        if "senha_atual" not in payload and "current_password" in payload:
            payload["senha_atual"] = payload["current_password"]
        if "nova_senha" not in payload and "new_password" in payload:
            payload["nova_senha"] = payload["new_password"]
        if "confirmar_nova_senha" not in payload and "confirm_password" in payload:
            payload["confirmar_nova_senha"] = payload["confirm_password"]

        if isinstance(payload.get("endereco"), dict):
            end = payload["endereco"]
            for campo in ("cep", "logradouro", "numero", "complemento", "bairro", "cidade"):
                if campo not in payload and campo in end:
                    payload[campo] = end[campo]
            if "estado" not in payload:
                if "estado" in end:
                    payload["estado"] = end["estado"]
                elif "estado_uf" in end:
                    payload["estado"] = end["estado_uf"]
        return payload

    @field_validator("name")
    @classmethod
    def validar_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        limpo = v.strip()
        if len(limpo) < 2:
            raise ValueError("O nome deve ter no mínimo 2 caracteres.")
        if not any(c.isalpha() for c in limpo):
            raise ValueError("O nome deve conter letras.")
        return limpo

    @field_validator("cep")
    @classmethod
    def validar_cep_opcional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        digitos = "".join(filter(str.isdigit, v))
        if len(digitos) != 8:
            raise ValueError("O CEP deve conter exatamente 8 dígitos numéricos.")
        return digitos

    @field_validator("logradouro", "numero", "bairro", "cidade", "city")
    @classmethod
    def validar_texto_nao_vazio(cls, v: Optional[str], info) -> Optional[str]:
        if v is None:
            return None
        limpo = v.strip()
        if not limpo:
            raise ValueError(f"O campo '{info.field_name}' não pode ser vazio.")
        return limpo

    @field_validator("complemento")
    @classmethod
    def validar_complemento_opcional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        limpo = v.strip()
        return limpo if limpo else None

    @field_validator("estado", "state")
    @classmethod
    def validar_uf_opcional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        uf = v.strip().upper()
        if uf not in UFS_VALIDAS:
            raise ValueError(f"Estado '{v}' inválido. Deve ser uma sigla de UF brasileira válida.")
        return uf

    @field_validator("bio")
    @classmethod
    def validar_bio_opcional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        limpo = v.strip()
        if len(limpo) < 10:
            raise ValueError("A biografia deve ter no mínimo 10 caracteres.")
        return limpo

    @field_validator("specialties")
    @classmethod
    def validar_specialties_opcional(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        limpas = [s.strip() for s in v if isinstance(s, str) and s.strip()]
        if not limpas:
            raise ValueError("Informe ao menos uma especialidade válida.")
        return limpas

    @field_validator("data_nascimento")
    @classmethod
    def validar_data_nascimento_opcional(cls, v: Optional[date]) -> Optional[date]:
        if v is None:
            return None
        hoje = date.today()
        if v > hoje:
            raise ValueError("A data de nascimento não pode ser no futuro.")
        idade = hoje.year - v.year - ((hoje.month, hoje.day) < (v.month, v.day))
        if idade < 18:
            raise ValueError("O usuário deve ter no mínimo 18 anos.")
        if idade > 120:
            raise ValueError("Data de nascimento inválida.")
        return v

    @model_validator(mode="after")
    def validar_alteracao_senha(self):
        if self.nova_senha is not None:
            if len(self.nova_senha) < 8:
                raise ValueError("A nova senha deve conter no mínimo 8 caracteres.")
            if not any(c.isalpha() for c in self.nova_senha):
                raise ValueError("A nova senha deve conter pelo menos uma letra.")
            if not any(c.isdigit() for c in self.nova_senha):
                raise ValueError("A nova senha deve conter pelo menos um número.")
            if self.confirmar_nova_senha is not None and self.nova_senha != self.confirmar_nova_senha:
                raise ValueError("A confirmação de senha não confere com a nova senha informada.")
        return self



class AdminBase(UserBase):
    """Campos base de um Administrador."""

    pass


class AdminCreate(AdminBase):
    """Schema de payload para cadastro de um novo Administrador."""

    password: str = Field(..., min_length=8, max_length=128, description="Senha com no mínimo 8 caracteres")


class AdminRead(UserRead):
    """Schema de resposta para exibição pública de um Administrador (sem expor hash de senha)."""

    pass


class LoginRequest(BaseModel):
    """Schema para autenticação (login) de usuários."""

    email: EmailStr
    password: str = Field(..., max_length=128, description="Senha de acesso")

    @field_validator("email", mode="before")
    @classmethod
    def normalizar_email(cls, v: Any) -> str:
        limpo = (v or "").strip().lower() if isinstance(v, str) else ""
        if not limpo:
            raise ValueError("O e-mail é obrigatório.")
        if not EMAIL_REGEX.match(limpo):
            raise ValueError("E-mail com formato inválido.")
        return limpo

    @model_validator(mode="before")
    @classmethod
    def accept_senha_alias(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "password" not in data and "senha" in data:
                data["password"] = data["senha"]
        return data

    @field_validator("password")
    @classmethod
    def validar_senha(cls, v: str) -> str:
        if not (v or "").strip():
            raise ValueError("A senha é obrigatória.")
        return v


class TokenResponse(BaseModel):
    """Schema para resposta de emissão de token JWT."""

    access_token: str
    token_type: str = "bearer"
    user: Optional[UserRead] = None


UsuarioAutenticado = UserRead
LoginResponse = TokenResponse



# ---------------------------------------------------------------------------
# Schemas de Endereço
# ---------------------------------------------------------------------------


class EnderecoSchema(BaseModel):
    """Schema com os dados do endereço estruturado do cliente."""

    cep: str = Field(..., max_length=9, description="CEP do endereço (com ou sem pontuação)")
    logradouro: str = Field(..., max_length=255, description="Logradouro / Rua / Avenida")
    numero: str = Field(..., max_length=50, description="Número residencial")
    complemento: Optional[str] = Field(None, max_length=255, description="Complemento do endereço")
    bairro: str = Field(..., max_length=100, description="Bairro")
    cidade: str = Field(..., max_length=100, description="Cidade")
    estado: str = Field(..., min_length=2, max_length=2, description="Sigla da UF (2 caracteres)")

    model_config = {"from_attributes": True}

    @field_validator("cep")
    @classmethod
    def validar_cep(cls, valor: str) -> str:
        digitos = "".join(filter(str.isdigit, valor or ""))
        if len(digitos) != 8:
            raise ValueError("O CEP deve conter exatamente 8 dígitos numéricos.")
        return digitos

    @field_validator("logradouro", "numero", "bairro", "cidade")
    @classmethod
    def validar_campos_obrigatorios(cls, valor: str, info) -> str:
        campo = info.field_name
        limpo = valor.strip() if valor else ""
        if not limpo:
            raise ValueError(f"O campo '{campo}' não pode ser vazio.")
        return limpo

    @field_validator("estado")
    @classmethod
    def validar_estado(cls, valor: str) -> str:
        uf = (valor or "").strip().upper()
        if uf not in UFS_VALIDAS:
            raise ValueError(f"Estado '{valor}' inválido. Deve ser uma sigla de UF brasileira válida.")
        return uf

    @field_validator("complemento")
    @classmethod
    def validar_complemento(cls, valor: Optional[str]) -> Optional[str]:
        if valor is not None:
            limpo = valor.strip()
            return limpo if limpo else None
        return None


# ---------------------------------------------------------------------------
# Schemas de Cliente
# ---------------------------------------------------------------------------


class ClienteBase(BaseModel):
    """Campos base do cliente."""

    nome: str = Field(..., max_length=255, description="Nome completo do cliente")
    email: str = Field(..., max_length=255, description="E-mail único do cliente")
    cpf: str = Field(..., max_length=14, description="CPF com ou sem formatação")
    data_nascimento: date
    endereco: EnderecoSchema

    @field_validator("nome")
    @classmethod
    def validar_nome(cls, valor: str) -> str:
        limpo = (valor or "").strip()
        if len(limpo) < 3:
            raise ValueError("O nome deve ter no mínimo 3 caracteres.")
        if not any(c.isalpha() for c in limpo):
            raise ValueError("O nome deve conter letras.")
        return limpo

    @field_validator("email")
    @classmethod
    def validar_email(cls, valor: str) -> str:
        limpo = (valor or "").strip().lower()
        if not EMAIL_REGEX.match(limpo):
            raise ValueError("E-mail com formato inválido.")
        return limpo

    @field_validator("cpf")
    @classmethod
    def validar_cpf(cls, valor: str) -> str:
        digitos = "".join(filter(str.isdigit, str(valor or "")))
        if len(digitos) != 11:
            raise ValueError("O CPF deve conter exatamente 11 dígitos numéricos.")

        # Rejeita CPFs com todos os dígitos repetidos (ex: 111.111.111-11)
        if digitos == digitos[0] * 11:
            raise ValueError("CPF inválido.")

        # Validação do primeiro dígito verificador
        soma_1 = sum(int(d) * peso for d, peso in zip(digitos[:9], range(10, 1, -1)))
        resto_1 = (soma_1 * 10) % 11
        d1 = 0 if resto_1 >= 10 else resto_1
        if d1 != int(digitos[9]):
            raise ValueError("Dígito verificador do CPF inválido.")

        # Validação do segundo dígito verificador
        soma_2 = sum(int(d) * peso for d, peso in zip(digitos[:10], range(11, 1, -1)))
        resto_2 = (soma_2 * 10) % 11
        d2 = 0 if resto_2 >= 10 else resto_2
        if d2 != int(digitos[10]):
            raise ValueError("Dígito verificador do CPF inválido.")

        return digitos

    @field_validator("data_nascimento")
    @classmethod
    def validar_data_nascimento(cls, valor: date) -> date:
        hoje = date.today()
        if valor > hoje:
            raise ValueError("A data de nascimento não pode ser no futuro.")

        # Cálculo preciso da idade considerando dia e mês
        idade = hoje.year - valor.year - ((hoje.month, hoje.day) < (valor.month, valor.day))
        if idade < 18:
            raise ValueError("O cliente deve ter no mínimo 18 anos.")
        if idade > 120:
            raise ValueError("Data de nascimento inválida.")

        return valor


class ClienteCreate(ClienteBase):
    """Schema para cadastro de um novo cliente, incluindo senha e confirmação."""

    senha: str = Field(..., max_length=128, description="Senha de acesso")
    confirmar_senha: str = Field(..., max_length=128, description="Confirmação de senha")

    @field_validator("senha")
    @classmethod
    def validar_senha(cls, valor: str) -> str:
        if len(valor or "") < 8:
            raise ValueError("A senha deve conter no mínimo 8 caracteres.")
        if not any(c.isalpha() for c in valor):
            raise ValueError("A senha deve conter pelo menos uma letra.")
        if not any(c.isdigit() for c in valor):
            raise ValueError("A senha deve conter pelo menos um número.")
        return valor

    @model_validator(mode="after")
    def validar_confirmacao_senha(self):
        if self.senha != self.confirmar_senha:
            raise ValueError("A confirmação de senha não confere com a senha informada.")
        return self


class ClienteRead(ClienteBase):
    """Schema para resposta dos dados do cliente (sem expor credenciais)."""

    id: int
    criado_em: datetime
    email_verificado: bool = False

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Schemas de Verificação de E-mail
# ---------------------------------------------------------------------------


class ConfirmarVerificacaoRequest(BaseModel):
    """Payload de confirmação do token recebido por e-mail."""

    token: str = Field(
        ...,
        min_length=16,
        max_length=256,
        description="Token de verificação recebido no link enviado por e-mail",
    )


class ReenviarVerificacaoRequest(BaseModel):
    """Payload de solicitação de reenvio do e-mail de verificação."""

    email: str = Field(..., max_length=255, description="E-mail informado no cadastro")

    @field_validator("email")
    @classmethod
    def validar_email(cls, valor: str) -> str:
        limpo = (valor or "").strip().lower()
        if not EMAIL_REGEX.match(limpo):
            raise ValueError("E-mail com formato inválido.")
        return limpo


class MensagemResponse(BaseModel):
    """Resposta genérica contendo apenas uma mensagem ao usuário."""

    mensagem: str


class VerificacaoConfirmadaResponse(BaseModel):
    """Resultado da confirmação de e-mail."""

    email: str = Field(..., description="E-mail confirmado")
    email_verificado: bool = Field(
        ..., description="Indica que o endereço de e-mail está confirmado"
    )
    mensagem: str = Field(..., description="Mensagem de retorno para o usuário")


# ---------------------------------------------------------------------------
# Schemas de Recuperação de Senha (issue #75)
# ---------------------------------------------------------------------------


class SolicitarRecuperacaoSenhaRequest(ReenviarVerificacaoRequest):
    """Payload de solicitação do link de redefinição de senha."""


class RedefinirSenhaRequest(BaseModel):
    """Payload de definição de uma nova senha a partir do token recebido por e-mail."""

    token: str = Field(
        ...,
        min_length=16,
        max_length=256,
        description="Token de redefinição recebido no link enviado por e-mail",
    )
    nova_senha: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="Nova senha com no mínimo 8 caracteres",
    )
    confirmar_nova_senha: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="Confirmação da nova senha",
    )

    @field_validator("nova_senha")
    @classmethod
    def validar_nova_senha(cls, valor: str) -> str:
        ClienteCreate.validar_senha(valor)
        if not (any(c.isupper() for c in valor) and any(c.islower() for c in valor)):
            raise ValueError("A nova senha deve conter letras maiúsculas e minúsculas.")
        if not any(not c.isalnum() and not c.isspace() for c in valor):
            raise ValueError("A nova senha deve conter pelo menos um caractere especial.")
        return valor

    @model_validator(mode="after")
    def validar_confirmacao(self):
        if self.nova_senha != self.confirmar_nova_senha:
            raise ValueError("A confirmação de senha não confere com a nova senha informada.")
        return self


# ---------------------------------------------------------------------------
# Schemas de Profissional
# ---------------------------------------------------------------------------


class ProfessionalBase(BaseModel):
    """Campos base do perfil de um profissional."""

    name: str = Field(..., min_length=2, max_length=100, description="Nome completo do profissional")
    email: str = Field(..., max_length=255, description="E-mail de contato")
    phone: Optional[str] = Field(None, max_length=20, description="Telefone ou celular com DDD")
    bio: str = Field(..., min_length=10, max_length=2000, description="Biografia detalhada e apresentação aos clientes")
    service_radius_km: float = Field(..., ge=1.0, description="Raio de atendimento em km (mínimo 1 km)")
    specialties: List[str] = Field(..., min_length=1, description="Lista de especialidades do profissional")
    cep: Optional[str] = Field(None, max_length=9, description="CEP do profissional")
    logradouro: Optional[str] = Field(None, max_length=255, description="Logradouro do profissional")
    numero: Optional[str] = Field(None, max_length=50, description="Número do endereço")
    complemento: Optional[str] = Field(None, max_length=255, description="Complemento do endereço")
    bairro: Optional[str] = Field(None, max_length=100, description="Bairro do profissional")
    city: Optional[str] = Field(None, max_length=100, description="Cidade base do profissional")
    state: Optional[str] = Field(None, min_length=2, max_length=2, description="Sigla do estado (ex: SP)")
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0, description="Latitude opcional")
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0, description="Longitude opcional")

    @field_validator("cep")
    @classmethod
    def validate_cep_optional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        digits = "".join(filter(str.isdigit, str(v)))
        if not digits:
            return None
        if len(digits) != 8:
            raise ValueError("O CEP deve conter exatamente 8 dígitos numéricos.")
        return digits

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if len(cleaned) < 2:
            raise ValueError("O nome deve ter no mínimo 2 caracteres.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = (v or "").strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("E-mail com formato inválido.")
        return cleaned

    @field_validator("state")
    @classmethod
    def validate_state(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            uf = v.strip().upper()
            if uf not in UFS_VALIDAS:
                raise ValueError(f"Estado '{v}' inválido. Deve ser uma sigla de UF brasileira válida.")
            return uf
        return None

    @field_validator("specialties")
    @classmethod
    def validate_specialties(cls, v: List[str]) -> List[str]:
        cleaned = [s.strip() for s in v if isinstance(s, str) and s.strip()]
        if not cleaned:
            raise ValueError("O profissional deve possuir ao menos uma especialidade válida.")
        return cleaned


class ProfessionalCreate(ProfessionalBase):
    """Schema para criação do perfil do profissional."""

    password: Optional[str] = Field(None, min_length=8, max_length=128, description="Senha de acesso")

    @model_validator(mode="before")
    @classmethod
    def accept_aliases_and_nested(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # name / nome
            if "name" not in data and "nome" in data:
                data["name"] = data["nome"]
            # phone / telefone
            if "phone" not in data and "telefone" in data:
                data["phone"] = data["telefone"]
            # specialties / especialidades
            if "specialties" not in data and "especialidades" in data:
                data["specialties"] = data["especialidades"]
            # service_radius_km / raio_atendimento_km / raio_atendimento
            if "service_radius_km" not in data:
                if "raio_atendimento_km" in data:
                    data["service_radius_km"] = data["raio_atendimento_km"]
                elif "raio_atendimento" in data:
                    data["service_radius_km"] = data["raio_atendimento"]
            # endereco -> cep / logradouro / numero / complemento / bairro / city / state
            if "endereco" in data and isinstance(data["endereco"], dict):
                end = data["endereco"]
                for campo in ("cep", "logradouro", "numero", "complemento", "bairro"):
                    if campo not in data and campo in end:
                        data[campo] = end[campo]
                if "city" not in data and "cidade" in end:
                    data["city"] = end["cidade"]
                if "state" not in data:
                    if "estado" in end:
                        data["state"] = end["estado"]
                    elif "estado_uf" in end:
                        data["state"] = end["estado_uf"]
            # city / cidade direta
            if "city" not in data and "cidade" in data:
                data["city"] = data["cidade"]
            # state / estado direto
            if "state" not in data:
                if "estado" in data:
                    data["state"] = data["estado"]
                elif "estado_uf" in data:
                    data["state"] = data["estado_uf"]
            # password / senha
            if "password" not in data and "senha" in data:
                data["password"] = data["senha"]
        return data


class ProfessionalUpdate(BaseModel):
    """Schema para atualização dos dados do profissional."""

    name: Optional[str] = Field(None, min_length=2, max_length=100)
    email: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=20)
    bio: Optional[str] = Field(None, min_length=10, max_length=2000)
    service_radius_km: Optional[float] = Field(None, ge=1.0)
    specialties: Optional[List[str]] = Field(None, min_length=1)
    cep: Optional[str] = Field(None, max_length=9)
    logradouro: Optional[str] = Field(None, max_length=255)
    numero: Optional[str] = Field(None, max_length=50)
    complemento: Optional[str] = Field(None, max_length=255)
    bairro: Optional[str] = Field(None, max_length=100)
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, min_length=2, max_length=2)
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0)
    is_active: Optional[bool] = None

    @field_validator("cep")
    @classmethod
    def validate_cep_optional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        digits = "".join(filter(str.isdigit, str(v)))
        if not digits:
            return None
        if len(digits) != 8:
            raise ValueError("O CEP deve conter exatamente 8 dígitos numéricos.")
        return digits

    @field_validator("name", "email", "bio", "service_radius_km", "specialties", "is_active", mode="before")
    @classmethod
    def reject_null_on_non_nullable_fields(cls, v, info):
        if v is None:
            raise ValueError(f"O campo '{info.field_name}' não pode ser nulo.")
        return v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            cleaned = v.strip()
            if len(cleaned) < 2:
                raise ValueError("O nome deve ter no mínimo 2 caracteres.")
            return cleaned
        return None

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            cleaned = v.strip().lower()
            if not EMAIL_REGEX.match(cleaned):
                raise ValueError("E-mail com formato inválido.")
            return cleaned
        return None

    @field_validator("state")
    @classmethod
    def validate_state(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            uf = v.strip().upper()
            if uf not in UFS_VALIDAS:
                raise ValueError(f"Estado '{v}' inválido. Deve ser uma sigla de UF brasileira válida.")
            return uf
        return None

    @field_validator("specialties")
    @classmethod
    def validate_specialties(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        cleaned = [s.strip() for s in v if isinstance(s, str) and s.strip()]
        if not cleaned:
            raise ValueError("Ao atualizar as especialidades, ao menos uma deve ser informada.")
        return cleaned


from models import (
    AgendamentoStatus as AgendamentoStatusEnum,
    DenunciaModeracaoAcao as DenunciaModeracaoAcaoEnum,
    DenunciaMotivo as DenunciaMotivoEnum,
    DenunciaStatus as DenunciaStatusEnum,
    DocumentType as DocumentTypeEnum,
    ProfessionalApprovalStatus as ProfessionalApprovalStatusEnum,
)


class ProfessionalRead(ProfessionalBase):
    """Schema para leitura e serialização do perfil do profissional."""

    id: int
    is_active: bool
    approval_status: str = ProfessionalApprovalStatusEnum.PENDING.value
    approval_notes: Optional[str] = None
    approved_at: Optional[datetime] = None
    average_rating: Optional[float] = Field(None, description="Nota média de avaliações (1.0 a 5.0) ou None se não avaliado")
    reviews_count: int = Field(0, description="Total de avaliações recebidas")
    distance_km: Optional[float] = Field(None, description="Distância em km entre o endereço do cliente e o profissional")
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


T = TypeVar("T")


class ProfessionalPublicRead(BaseModel):
    """
    Schema seguro para busca e diretório público de profissionais.
    Garante conformidade com a LGPD através do mascaramento de e-mail e telefone
    no lado do servidor, sem expor PII a scrapers e acessos não autorizados.
    """

    id: int
    name: str
    email: str = Field(..., description="E-mail parcialmente mascarado para proteção de dados")
    phone: Optional[str] = Field(None, description="Telefone parcialmente mascarado para proteção de dados")
    bio: str
    service_radius_km: float
    specialties: List[str]
    bairro: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    is_active: bool
    approval_status: str
    average_rating: Optional[float] = Field(None, description="Nota média de avaliações (1.0 a 5.0) ou None se não avaliado")
    reviews_count: int = Field(0, description="Total de avaliações recebidas")
    distance_km: Optional[float] = Field(None, description="Distância em km entre o endereço do cliente e o profissional")
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("email", mode="before")
    @classmethod
    def mask_email_server_side(cls, v: Optional[str]) -> str:
        """Aplica mascaramento de e-mail conforme LGPD: jo***o@dominio.com"""
        if not v or "@" not in str(v):
            return "E-mail protegido"
        raw = str(v).strip().lower()
        user_part, domain = raw.split("@", 1)
        if len(user_part) <= 2:
            masked_user = f"{user_part[0]}***"
        else:
            masked_user = f"{user_part[:2]}***{user_part[-1]}"
        return f"{masked_user}@{domain}"

    @field_validator("phone", mode="before")
    @classmethod
    def mask_phone_server_side(cls, v: Optional[str]) -> Optional[str]:
        """Aplica mascaramento de telefone conforme LGPD: (11) 9****-**45"""
        if not v:
            return None
        digits = "".join(filter(str.isdigit, str(v)))
        if len(digits) < 8:
            return "Telefone protegido"
        if len(digits) == 11:  # Celular com DDD (XX) 9XXXX-XXXX
            return f"({digits[:2]}) {digits[2]}****-**{digits[-2:]}"
        if len(digits) == 10:  # Fixo com DDD (XX) XXXX-XXXX
            return f"({digits[:2]}) {digits[2]}***-**{digits[-2:]}"
        return f"***-**{digits[-4:]}"


class PaginatedResponse(BaseModel, Generic[T]):
    """Envelope de paginação contendo metadados de navegação e busca."""

    items: List[T]
    total: int = Field(..., ge=0, description="Total absoluto de itens encontrados")
    page: int = Field(..., ge=1, description="Número da página atual")
    size: int = Field(..., ge=1, description="Quantidade de itens por página")
    pages: int = Field(..., ge=0, description="Total de páginas disponíveis")
    has_more: bool = Field(..., description="Indica se há páginas subsequentes")
    detected_suggestion: Optional[str] = Field(
        None, description="Sugestão de correção ortográfica calculada pelo servidor"
    )


class SpecialtyCategoryRead(BaseModel):
    """Schema para catálogo canônico de especialidades da plataforma."""

    id: str
    name: str
    slug: str
    icon: str
    description: str
    professionals_count: int = Field(0, ge=0)


class ProfessionalContactRequest(BaseModel):
    """Payload de solicitação de contato / orçamento com o profissional."""

    client_name: str = Field(..., min_length=2, max_length=100)
    client_email: str = Field(..., max_length=255)
    client_phone: Optional[str] = Field(None, max_length=20)
    service_category: str = Field(..., min_length=2, max_length=100)
    message: str = Field(..., min_length=10, max_length=2000)
    client_city: Optional[str] = Field(None, max_length=100)

    @field_validator("client_name", mode="before")
    @classmethod
    def validate_client_name(cls, v: str) -> str:
        if not isinstance(v, str):
            return v
        cleaned = re.sub(r"[\r\n\x00-\x1f]+", " ", v).strip()
        if len(cleaned) < 2:
            raise ValueError("O nome do cliente deve ter no mínimo 2 caracteres.")
        return cleaned

    @field_validator("client_email", mode="before")
    @classmethod
    def validate_client_email(cls, v: str) -> str:
        if not isinstance(v, str):
            return v
        if "\r" in v or "\n" in v:
            raise ValueError("E-mail contém caracteres de controle inválidos.")
        cleaned = v.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("E-mail com formato inválido.")
        return cleaned

    @field_validator("service_category", mode="before")
    @classmethod
    def validate_service_category(cls, v: str) -> str:
        if not isinstance(v, str):
            return v
        cleaned = re.sub(r"[\r\n\x00-\x1f]+", " ", v).strip()
        if len(cleaned) < 2:
            raise ValueError("A categoria do serviço deve ter no mínimo 2 caracteres.")
        return cleaned

    @field_validator("client_phone", "client_city", mode="before")
    @classmethod
    def validate_optional_single_line(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not isinstance(v, str):
            return v
        cleaned = re.sub(r"[\r\n\x00-\x1f]+", " ", v).strip()
        return cleaned or None

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if len(cleaned) < 10:
            raise ValueError("A mensagem deve ter no mínimo 10 caracteres.")
        if "<script" in cleaned.lower() or "</script>" in cleaned.lower():
            raise ValueError("A mensagem contém caracteres ou scripts inválidos.")
        return cleaned


class ProfessionalContactResponse(BaseModel):
    """Resposta de confirmação de envio da solicitação de orçamento."""

    success: bool = True
    message: str
    professional_id: int
    professional_name: str
    contacted_at: datetime


# ---------------------------------------------------------------------------
# Schemas de Documentos do Profissional
# ---------------------------------------------------------------------------


class ProfessionalDocumentRead(BaseModel):
    """Schema para visualização de metadados de documento anexado pelo profissional."""

    id: int
    professional_id: int
    document_type: str
    file_name: str
    file_size: int
    mime_type: str
    uploaded_at: datetime
    download_url: Optional[str] = None

    model_config = {"from_attributes": True}


class ProfessionalDocumentsSummaryRead(BaseModel):
    """Resumo da documentação enviada pelo profissional para validação cadastral."""

    professional_id: int
    approval_status: str
    approval_notes: Optional[str] = None
    has_photo_id: bool
    has_proof_of_residence: bool
    has_technical_certificate: bool
    has_profile_photo: bool
    is_complete: bool = Field(
        ...,
        description="Indica se os documentos mínimos obrigatórios (documento com foto e comprovante de residência) foram enviados.",
    )
    documents: List[ProfessionalDocumentRead]


class ProfessionalDocumentsMeSummaryRead(ProfessionalDocumentsSummaryRead):
    """
    Resumo dos documentos do profissional autenticado (`/me`), com o estado do
    envio para análise derivado — sem novo enum:

    - `submitted_at` nulo -> rascunho;
    - `approval_status == "rejected"` -> pode corrigir e reenviar;
    - caso contrário (com `submitted_at` preenchido) -> em análise/aprovado, edição bloqueada.
    """

    submitted_at: Optional[datetime] = Field(
        None,
        description="Momento (UTC) do último envio para análise; nulo enquanto o envio for rascunho.",
    )
    can_submit: bool = Field(
        ...,
        description="True quando os 2 documentos obrigatórios estão anexados e o envio não está bloqueado.",
    )
    missing_required: List[str] = Field(
        ...,
        description="Tipos de documento obrigatórios ainda ausentes (photo_id, proof_of_residence).",
    )


# ---------------------------------------------------------------------------
# Schemas de Moderação Administrativa de Profissionais (Issue #64)
# ---------------------------------------------------------------------------


class ProfessionalModerationItemRead(BaseModel):
    """Item da fila/listagem de moderação para administradores."""

    id: int
    name: str
    email: str
    phone: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    specialties: List[str]
    approval_status: str
    approval_notes: Optional[str] = None
    documents_submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    approved_by_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    documents_count: int = 0
    has_photo_id: bool = False
    has_proof_of_residence: bool = False
    has_technical_certificate: bool = False
    has_profile_photo: bool = False
    is_complete: bool = False

    model_config = {"from_attributes": True}


class ProfessionalModerationReviewRead(BaseModel):
    """Dados cadastrais completos e documentos anexados para auditoria administrativa."""

    id: int
    name: str
    email: str
    phone: Optional[str] = None
    bio: str
    service_radius_km: float
    specialties: List[str]
    bairro: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    is_active: bool
    approval_status: str
    approval_notes: Optional[str] = None
    documents_submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    approved_by_id: Optional[int] = None
    approved_by_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    is_complete: bool
    documents: List[ProfessionalDocumentRead] = []

    model_config = {"from_attributes": True}


class ProfessionalRejectPayload(BaseModel):
    """Payload obrigatório para rejeição de documentos do profissional."""

    reason: str = Field(
        ...,
        min_length=5,
        max_length=1000,
        description="Justificativa da reprovação dos documentos enviada ao profissional.",
    )

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, v: str) -> str:
        cleaned = v.strip() if v else ""
        if len(cleaned) < 5:
            raise ValueError("O motivo da rejeição deve ter no mínimo 5 caracteres válidos.")
        return cleaned


class ProfessionalModerationDecisionRead(BaseModel):
    """Resposta estruturada após uma ação de aprovação ou rejeição administrativa."""

    id: int
    name: str
    email: str
    approval_status: str
    approval_notes: Optional[str] = None
    approved_at: Optional[datetime] = None
    approved_by_id: Optional[int] = None
    updated_at: datetime
    message: str

    model_config = {"from_attributes": True}


# =============================================================================
# Schemas para Orçamentos e Notificações (Issues #22 / #34 / #29)
# =============================================================================


def _garantir_utc(v: Optional[datetime]) -> Optional[datetime]:
    if isinstance(v, datetime) and v.tzinfo is None:
        return v.replace(tzinfo=timezone.utc)
    return v


class OrcamentoFotoRead(BaseModel):
    """Schema de leitura para uma foto anexada ao orçamento."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    orcamento_id: int
    nome_original: str
    tamanho_bytes: int
    mime_type: str
    enviado_em: datetime
    url_download: Optional[str] = None

    _utc = field_validator("enviado_em", mode="after")(_garantir_utc)


class OrcamentoCreate(BaseModel):
    """Schema para validação de dados textuais da solicitação de orçamento."""

    professional_id: int = Field(..., gt=0, description="ID do profissional destinatário")
    descricao: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Descrição detalhada do problema ou serviço necessário",
    )
    cliente_nome: Optional[str] = Field(
        None,
        min_length=2,
        max_length=100,
        description="Nome do cliente solicitante (se não autenticado)",
    )
    cliente_email: Optional[EmailStr] = Field(
        None,
        description="E-mail de contato para retorno do orçamento",
    )
    cliente_telefone: Optional[str] = Field(
        None,
        max_length=20,
        description="Telefone/WhatsApp para alinhamento da visita",
    )


class OrcamentoRead(BaseModel):
    """Schema de retorno detalhado de um orçamento com fotos e status."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    cliente_id: Optional[int] = None
    cliente_nome: str
    cliente_email: str
    cliente_telefone: Optional[str] = None
    professional_id: int
    professional_name: Optional[str] = None
    descricao: str
    status: str
    valor_estimado: Optional[float] = None
    resposta_profissional: Optional[str] = None
    respondido_em: Optional[datetime] = None
    motivo_recusa: Optional[str] = None
    justificativa_recusa: Optional[str] = None
    data_prevista: Optional[datetime] = None
    decidido_em: Optional[datetime] = None
    criado_em: datetime
    atualizado_em: datetime
    fotos: List[OrcamentoFotoRead] = []

    _utc = field_validator(
        "respondido_em", "data_prevista", "decidido_em", "criado_em", "atualizado_em", mode="after"
    )(_garantir_utc)


class OrcamentoResponder(BaseModel):
    """Payload para o profissional responder com valor estimado e parecer técnico."""

    valor_estimado: float = Field(
        ...,
        gt=0,
        description="Valor estimado em reais para o serviço antes da visita",
    )
    resposta_profissional: str = Field(
        ...,
        min_length=5,
        max_length=2000,
        description="Observações técnicas, escopo considerado e condições da estimativa",
    )

    @field_validator("resposta_profissional")
    @classmethod
    def _normalizar_resposta(cls, v: str) -> str:
        v = (v or "").strip()
        if len(v) < 5:
            raise ValueError("O parecer técnico deve conter pelo menos 5 caracteres válidos.")
        return v


class OrcamentoAceitar(BaseModel):
    """Payload para o profissional aceitar a solicitação de orçamento (Issue #29)."""

    valor_estimado: Optional[float] = Field(
        None,
        gt=0,
        description="Valor estimado inicial em reais (opcional no aceite direto)",
    )
    mensagem: Optional[str] = Field(
        None,
        max_length=2000,
        description="Mensagem, parecer ou condições do aceite informados ao cliente",
    )
    data_prevista: Optional[datetime] = Field(
        None,
        description="Data e horário sugeridos para visita técnica ou realização do serviço",
    )

    @field_validator("mensagem")
    @classmethod
    def _normalizar_mensagem(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            cleaned = v.strip()
            return cleaned if cleaned else None
        return None

    @field_validator("data_prevista")
    @classmethod
    def _validar_data_prevista(cls, v: Optional[datetime]) -> Optional[datetime]:
        if v is not None:
            now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
            v_cmp = v if v.tzinfo is not None else v.replace(tzinfo=timezone.utc)
            if v_cmp < now:
                raise ValueError("A data prevista não pode ser uma data no passado.")
        return v


class OrcamentoRecusar(BaseModel):
    """Payload para o profissional recusar a solicitação de orçamento (Issue #29)."""

    motivo: str = Field(
        ...,
        min_length=3,
        max_length=150,
        description="Motivo resumido da recusa (ex: 'Agenda cheia', 'Fora do raio')",
    )
    justificativa_detalhada: Optional[str] = Field(
        None,
        max_length=2000,
        description="Explicação complementar detalhada para o cliente",
    )

    @field_validator("motivo")
    @classmethod
    def _normalizar_motivo(cls, v: str) -> str:
        v = (v or "").strip()
        if len(v) < 3:
            raise ValueError("Informe um motivo com pelo menos 3 caracteres visíveis.")
        return v

    @field_validator("justificativa_detalhada")
    @classmethod
    def _normalizar_justificativa(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            cleaned = v.strip()
            return cleaned if cleaned else None
        return None


class OrcamentoResumoCapacidade(BaseModel):
    """Resumo de capacidade de trabalho e métricas de solicitações para o profissional."""

    total: int = 0
    pendentes: int = 0
    aceitos: int = 0
    recusados: int = 0
    respondidos: int = 0


class OrcamentoAprovarEstimativaCliente(BaseModel):
    """Payload opcional para o cliente aprovar a estimativa enviada pelo profissional (Issue #98)."""

    mensagem: Optional[str] = Field(
        None,
        max_length=1000,
        description="Mensagem ou observação opcional do cliente ao aprovar a estimativa",
    )


class OrcamentoCancelarCliente(BaseModel):
    """Payload para o cliente cancelar solicitação ou recusar estimativa (Issue #98)."""

    motivo: Optional[str] = Field(
        None,
        max_length=500,
        description="Motivo do cancelamento ou recusa da estimativa pelo cliente",
    )


class NotificacaoRead(BaseModel):
    """Schema de notificação em tempo real ou persistida no banco."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_email: str
    titulo: str
    mensagem: str
    tipo: str
    referencia_id: Optional[int] = None
    lida: bool
    criada_em: datetime

    _utc = field_validator("criada_em", mode="after")(_garantir_utc)


# ---------------------------------------------------------------------------
# Schemas de Denúncia de Profissionais (issue #68)
# ---------------------------------------------------------------------------

# Limites do relato do cliente, compartilhados entre API e interface web.
DENUNCIA_DESCRICAO_MIN_CARACTERES = 20
DENUNCIA_DESCRICAO_MAX_CARACTERES = 2000


class DenunciaCreate(BaseModel):
    """Payload de criação de uma denúncia enviada pelo cliente autenticado."""

    professional_id: int = Field(
        ...,
        gt=0,
        description="ID do profissional denunciado (deve existir e estar ativo).",
    )
    motivo: str = Field(
        ...,
        description=(
            "Motivo padronizado da denúncia. Aceita: "
            f"{', '.join(m.value for m in DenunciaMotivoEnum)}."
        ),
    )
    descricao: str = Field(
        ...,
        description=(
            "Relato do ocorrido em texto livre, entre "
            f"{DENUNCIA_DESCRICAO_MIN_CARACTERES} e {DENUNCIA_DESCRICAO_MAX_CARACTERES} caracteres."
        ),
    )

    @field_validator("motivo")
    @classmethod
    def validar_motivo(cls, v: str) -> str:
        """Normaliza (minúsculas/sem espaços) e restringe aos motivos catalogados."""
        motivos_aceitos = [m.value for m in DenunciaMotivoEnum]
        normalizado = (v or "").strip().lower()
        if normalizado not in motivos_aceitos:
            raise ValueError(
                f"Motivo '{v}' inválido. Valores aceitos: {', '.join(motivos_aceitos)}."
            )
        return normalizado

    @field_validator("descricao")
    @classmethod
    def validar_descricao(cls, v: str) -> str:
        """Exige relato minimamente detalhado e limita o tamanho do texto."""
        texto = (v or "").strip()
        if len(texto) < DENUNCIA_DESCRICAO_MIN_CARACTERES:
            raise ValueError(
                "Descreva o ocorrido com pelo menos "
                f"{DENUNCIA_DESCRICAO_MIN_CARACTERES} caracteres para que a equipe consiga avaliar a denúncia."
            )
        if len(texto) > DENUNCIA_DESCRICAO_MAX_CARACTERES:
            raise ValueError(
                "A descrição da denúncia deve ter no máximo "
                f"{DENUNCIA_DESCRICAO_MAX_CARACTERES} caracteres."
            )
        return texto


class DenunciaRead(BaseModel):
    """Denúncia serializada na visão do cliente autor."""

    id: int
    cliente_id: int = Field(..., description="Autor da denúncia (derivado do token, nunca do payload).")
    professional_id: int
    professional_name: Optional[str] = Field(
        None,
        description="Nome do profissional denunciado (nulo se o cadastro não existir mais).",
    )
    motivo: str
    descricao: str
    status: str = Field(
        DenunciaStatusEnum.PENDENTE.value,
        description=(
            "Situação da denúncia. Toda denúncia nasce como 'pendente'; as demais "
            "transições pertencem à moderação do administrador (issue #23)."
        ),
    )
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DenunciaAdminRead(BaseModel):
    """Denúncia enriquecida com cliente autor, profissional denunciado e histórico para o painel admin."""

    id: int
    motivo: str
    descricao: str
    status: str
    created_at: datetime
    updated_at: datetime
    cliente_id: int
    cliente_nome: Optional[str] = None
    cliente_email: Optional[str] = None
    professional_id: int
    professional_name: Optional[str] = None
    professional_email: Optional[str] = None
    professional_is_active: bool = True
    professional_total_denuncias: int = 0
    total_denuncias_profissional: int = 0
    # Trilha de auditoria da decisão de moderação (issue #99, Fatia 2). Fica
    # nula enquanto a denúncia não recebe decisão administrativa.
    moderacao_acao: Optional[str] = None
    moderacao_parecer: Optional[str] = None
    moderado_em: Optional[datetime] = None
    moderado_por_id: Optional[int] = None
    moderado_por_nome: Optional[str] = None

    model_config = {"from_attributes": True}


class DenunciaAdminResumoRead(BaseModel):
    """Contadores consolidados de denúncias para os cards do painel administrativo."""

    total: int = 0
    pendentes: int = 0
    em_analise: int = 0
    resolvidas_banimento: int = 0
    rejeitadas: int = 0
    arquivadas: int = 0


# Aliases aceitos pelo payload de moderação, mapeados para a ação canônica
# gravada em `denuncias.moderacao_acao`. O cliente HTTP pode usar o nome que
# aparece na issue ("aprovar_banimento", "suspender_profissional", "rejeitar",
# "arquivar", ...) sem acoplar o frontend ao valor persistido.
DENUNCIA_MODERACAO_ALIASES = {
    "banimento": DenunciaModeracaoAcaoEnum.BANIMENTO.value,
    "banir": DenunciaModeracaoAcaoEnum.BANIMENTO.value,
    "banir_profissional": DenunciaModeracaoAcaoEnum.BANIMENTO.value,
    "aprovar_banimento": DenunciaModeracaoAcaoEnum.BANIMENTO.value,
    "suspender": DenunciaModeracaoAcaoEnum.BANIMENTO.value,
    "suspender_profissional": DenunciaModeracaoAcaoEnum.BANIMENTO.value,
    "arquivamento": DenunciaModeracaoAcaoEnum.ARQUIVAMENTO.value,
    "arquivar": DenunciaModeracaoAcaoEnum.ARQUIVAMENTO.value,
    "arquivar_denuncia": DenunciaModeracaoAcaoEnum.ARQUIVAMENTO.value,
    "arquivar_denúncia": DenunciaModeracaoAcaoEnum.ARQUIVAMENTO.value,
    "improcedente": DenunciaModeracaoAcaoEnum.ARQUIVAMENTO.value,
    "rejeitar": DenunciaModeracaoAcaoEnum.ARQUIVAMENTO.value,
    "rejeitada": DenunciaModeracaoAcaoEnum.ARQUIVAMENTO.value,
    "reativacao": DenunciaModeracaoAcaoEnum.REATIVACAO.value,
    "reativar": DenunciaModeracaoAcaoEnum.REATIVACAO.value,
    "reativar_profissional": DenunciaModeracaoAcaoEnum.REATIVACAO.value,
    "reverter_banimento": DenunciaModeracaoAcaoEnum.REATIVACAO.value,
}

# Limites do parecer do moderador (auditoria da decisão).
DENUNCIA_PARECER_MIN_CARACTERES = 10
DENUNCIA_PARECER_MAX_CARACTERES = 2000


class DenunciaModerarPayload(BaseModel):
    """Payload de decisão do moderador sobre uma denúncia (issue #99, Fatia 2)."""

    acao: str = Field(
        ...,
        description=(
            "Decisão administrativa. Aceita banimento ("
            "aprovar_banimento/suspender_profissional), arquivamento "
            "(rejeitar/arquivar) ou reativacao (reativar_profissional)."
        ),
    )
    parecer: str = Field(
        ...,
        description=(
            "Justificativa da decisão, entre "
            f"{DENUNCIA_PARECER_MIN_CARACTERES} e "
            f"{DENUNCIA_PARECER_MAX_CARACTERES} caracteres. Fica registrada na "
            "trilha de auditoria da denúncia."
        ),
    )

    @field_validator("acao")
    @classmethod
    def validar_acao(cls, v: str) -> str:
        """Normaliza o alias recebido para a ação canônica persistida."""
        chave = (v or "").strip().lower()
        acao = DENUNCIA_MODERACAO_ALIASES.get(chave)
        if acao is None:
            aceitas = ", ".join(sorted(set(DENUNCIA_MODERACAO_ALIASES)))
            raise ValueError(f"Ação '{v}' inválida. Valores aceitos: {aceitas}.")
        return acao

    @field_validator("parecer")
    @classmethod
    def validar_parecer(cls, v: str) -> str:
        """Exige justificativa minimamente descritiva e limita o tamanho."""
        texto = (v or "").strip()
        if len(texto) < DENUNCIA_PARECER_MIN_CARACTERES:
            raise ValueError(
                "Descreva o parecer da moderação com pelo menos "
                f"{DENUNCIA_PARECER_MIN_CARACTERES} caracteres."
            )
        if len(texto) > DENUNCIA_PARECER_MAX_CARACTERES:
            raise ValueError(
                "O parecer da moderação deve ter no máximo "
                f"{DENUNCIA_PARECER_MAX_CARACTERES} caracteres."
            )
        return texto


# ---------------------------------------------------------------------------
# Schemas da agenda de disponibilidade e agendamento de slots (issue #78)
# ---------------------------------------------------------------------------

# Janela máxima consultável de uma vez na agenda (evita varreduras longas) e
# janela padrão usada quando o cliente não informa `data_fim` (calendário de 30
# dias consumido pela interface).
AGENDA_JANELA_MAX_DIAS = 60
AGENDA_JANELA_PADRAO_DIAS = 30

# Nomes dos dias da semana na convenção de `datetime.weekday()` (0 = segunda).
DIAS_SEMANA_NOMES = (
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
    "domingo",
)


def normalizar_datetime_utc(momento: datetime) -> datetime:
    """
    Converte um `datetime` (aware ou naive) para o padrão naive-UTC do projeto.

    Datas sem fuso são interpretadas como UTC — o mesmo instante que a agenda
    devolve — de forma que o cliente possa enviar de volta, sem conversão, o
    horário que escolheu na grade.
    """
    if momento.tzinfo is None:
        return momento
    return momento.astimezone(timezone.utc).replace(tzinfo=None)


class DisponibilidadeCreate(BaseModel):
    """Janela semanal de atendimento informada pelo profissional."""

    dia_semana: int = Field(
        ...,
        ge=0,
        le=6,
        description=f"Dia da semana na convenção de `datetime.weekday()`: 0 = {DIAS_SEMANA_NOMES[0]} ... 6 = {DIAS_SEMANA_NOMES[6]}.",
    )
    hora_inicio: time = Field(..., description="Início da janela de atendimento (HH:MM).")
    hora_fim: time = Field(..., description="Fim da janela de atendimento (HH:MM).")
    duracao_slot_min: int = Field(
        60,
        ge=5,
        le=480,
        description="Duração de cada slot em minutos (o intervalo entre dois atendimentos).",
    )

    @model_validator(mode="after")
    def validar_janela(self):
        """Garante uma janela coerente e com espaço para pelo menos um slot inteiro."""
        if self.hora_fim <= self.hora_inicio:
            raise ValueError("hora_fim deve ser posterior a hora_inicio.")

        minutos_janela = (
            self.hora_fim.hour * 60
            + self.hora_fim.minute
            - (self.hora_inicio.hour * 60 + self.hora_inicio.minute)
        )
        if minutos_janela < self.duracao_slot_min:
            raise ValueError(
                "A janela de atendimento precisa comportar pelo menos um slot "
                f"completo de {self.duracao_slot_min} minutos."
            )
        return self


class DisponibilidadeRead(BaseModel):
    """Janela semanal de atendimento já persistida."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    professional_id: int
    dia_semana: int
    hora_inicio: time
    hora_fim: time
    duracao_slot_min: int


class BloqueioAgendaCreate(BaseModel):
    """Payload para bloquear um dia inteiro ou faixa de horário específica na agenda (issue #16)."""

    data_hora_inicio: datetime = Field(
        ...,
        description="Início do bloqueio (ISO 8601; datas sem fuso são interpretadas como UTC).",
    )
    data_hora_fim: datetime = Field(
        ...,
        description="Fim do bloqueio (ISO 8601; deve ser posterior a data_hora_inicio).",
    )
    motivo: Optional[str] = Field(
        None,
        max_length=255,
        description="Motivo opcional da folga/indisponibilidade (ex.: Feriado, Consulta médica).",
    )

    @field_validator("data_hora_inicio", "data_hora_fim")
    @classmethod
    def normalizar_datas_utc(cls, v: datetime) -> datetime:
        """Converte datas aware/naive para o padrão naive-UTC da agenda."""
        return normalizar_datetime_utc(v)

    @field_validator("motivo")
    @classmethod
    def normalizar_motivo(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        limpo = v.strip()
        return limpo if limpo else None

    @model_validator(mode="after")
    def validar_intervalo(self):
        if self.data_hora_fim <= self.data_hora_inicio:
            raise ValueError("data_hora_fim deve ser posterior a data_hora_inicio.")
        return self


class BloqueioAgendaRead(BaseModel):
    """Bloqueio pontual de agenda persistido para o profissional (issue #16)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    professional_id: int
    data_hora_inicio: datetime
    data_hora_fim: datetime
    motivo: Optional[str] = None
    created_at: datetime


class AgendaSlotRead(BaseModel):
    """
    Slot de atendimento devolvido pela agenda.

    A agenda devolve apenas slots livres: horários já reservados, bloqueados
    (#16) ou no passado são omitidos. `disponivel` existe para manter o contrato
    estável caso a interface passe a exibir slots ocupados desabilitados.
    """

    data_hora_inicio: datetime = Field(..., description="Início do slot (UTC naive).")
    data_hora_fim: datetime = Field(..., description="Fim do slot (UTC naive).")
    disponivel: bool = Field(True, description="Sempre `true`: a agenda só devolve slots livres.")


class AgendaDiaRead(BaseModel):
    """Agenda de um dia: todos os dias da janela são devolvidos, mesmo sem grade."""

    data: date
    slots: List[AgendaSlotRead] = Field(
        default_factory=list,
        description="Slots livres do dia. Lista vazia = dia sem grade ou totalmente ocupado.",
    )


class AgendamentoCreate(BaseModel):
    """Payload de reserva de um slot da agenda."""

    professional_id: int = Field(..., gt=0, description="ID do profissional cujo slot será reservado.")
    data_hora_inicio: datetime = Field(
        ...,
        description=(
            "Início do slot escolhido, exatamente como devolvido por "
            "`GET /api/professionals/{id}/agenda`. Datas sem fuso são tratadas como UTC."
        ),
    )
    orcamento_id: Optional[int] = Field(
        None,
        gt=0,
        description="Solicitação de orçamento que originou o agendamento (opcional).",
    )

    @field_validator("data_hora_inicio")
    @classmethod
    def validar_data_futura(cls, v: datetime) -> datetime:
        """Normaliza para naive-UTC e recusa instantes que já passaram."""
        inicio = normalizar_datetime_utc(v)
        if inicio <= datetime.now(timezone.utc).replace(tzinfo=None):
            raise ValueError("O agendamento precisa ser feito para um horário no futuro.")
        return inicio


class AgendamentoRead(BaseModel):
    """Agendamento serializado para o cliente autor."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    professional_id: int
    cliente_id: int = Field(..., description="Cliente autor da reserva (derivado do token, nunca do payload).")
    orcamento_id: Optional[int] = None
    data_hora_inicio: datetime
    data_hora_fim: datetime
    status: str = Field(
        ...,
        description=f"Situação do agendamento: {', '.join(s.value for s in AgendamentoStatusEnum)}.",
    )
    motivo_cancelamento: Optional[str] = None
    cancelado_em: Optional[datetime] = None
    criado_em: datetime


class AgendamentoRecebidoRead(AgendamentoRead):
    """Agendamento recebido pelo profissional autenticado, incluindo dados de contato do cliente (issue #95)."""

    cliente_nome: Optional[str] = Field(
        None,
        description="Nome do cliente que realizou o agendamento.",
    )
    cliente_email: Optional[str] = Field(
        None,
        description="E-mail do cliente que realizou o agendamento.",
    )


class AgendamentoCancelarRequest(BaseModel):
    """Payload opcional para cancelamento de agendamento (issue #24)."""

    motivo: Optional[str] = Field(
        None,
        max_length=500,
        description="Motivo ou justificativa do cancelamento (opcional).",
    )


# ---------------------------------------------------------------------------
# Schemas de Pagamento via PIX e Cartão de Crédito - Mercado Pago (issue #18)
# ---------------------------------------------------------------------------

from models import (
    PagamentoMetodo as PagamentoMetodoEnum,
    PagamentoStatus as PagamentoStatusEnum,
)


def _garantir_utc_pagamento(v: Optional[datetime]) -> Optional[datetime]:
    """Normaliza timestamps naive do SQLite para UTC nos schemas de pagamento."""
    if isinstance(v, datetime) and v.tzinfo is None:
        return v.replace(tzinfo=timezone.utc)
    return v


class CartaoTokenizadoInput(BaseModel):
    """
    Dados tokenizados do cartão de crédito enviados pelo cliente (PCI-DSS SAQ-A / EP).

    `extra = "forbid"` rejeita com HTTP 422 qualquer tentativa de enviar `numero_cartao`,
    `pan`, `cvv` ou `validade` ao backend.
    """

    model_config = ConfigDict(extra="forbid")

    card_token: str = Field(
        ...,
        min_length=8,
        max_length=255,
        description="Token descartável de uso único gerado client-side no Mercado Pago.",
    )
    payment_method_id: str = Field(
        ...,
        min_length=2,
        max_length=30,
        description="Bandeira identificada pelo Mercado Pago (visa, master, elo, amex, hipercard).",
    )
    issuer_id: Optional[str] = Field(
        None,
        max_length=50,
        description="ID do banco emissor no Mercado Pago (opcional).",
    )
    nome_titular: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Nome impresso no cartão.",
    )
    cpf_titular: str = Field(
        ...,
        max_length=14,
        description="CPF do titular do cartão (validado por dígitos verificadores).",
    )
    device_session_id: Optional[str] = Field(
        None,
        max_length=128,
        description="Device fingerprint antifraude do Mercado Pago (X-meli-session-id).",
    )

    @field_validator("card_token", "payment_method_id")
    @classmethod
    def _limpar_identificadores(cls, v: str, info) -> str:
        limpo = (v or "").strip()
        if not limpo:
            raise ValueError(f"O campo '{info.field_name}' não pode ser vazio.")
        return limpo.lower() if info.field_name == "payment_method_id" else limpo

    @field_validator("nome_titular")
    @classmethod
    def _validar_nome_titular(cls, v: str) -> str:
        limpo = re.sub(r"[\r\n\x00-\x1f]+", " ", v or "").strip()
        if len(limpo) < 2:
            raise ValueError("O nome do titular deve conter pelo menos 2 caracteres.")
        return limpo

    @field_validator("cpf_titular")
    @classmethod
    def _validar_cpf_titular(cls, v: str) -> str:
        return ClienteBase.validar_cpf(v)


class PagamentoCreate(BaseModel):
    """
    Payload de criação de pagamento (PIX ou Cartão de Crédito tokenizado).

    O campo `valor` NÃO existe no payload (extra="forbid"): o servidor extrai o valor
    exclusivamente de `orcamento.valor_estimado` no banco de dados (Anti-Tampering).
    """

    model_config = ConfigDict(extra="forbid")

    orcamento_id: int = Field(..., gt=0, description="ID do orçamento aceito/respondido a ser pago.")
    agendamento_id: Optional[int] = Field(
        None,
        gt=0,
        description="ID do agendamento associado ao orçamento (opcional).",
    )
    metodo: str = Field(
        ...,
        description="Método de pagamento: 'pix' ou 'cartao_credito'.",
    )
    parcelas: int = Field(
        1,
        ge=1,
        le=12,
        description="Número de parcelas (1 para PIX; 1 a 12 para cartão de crédito).",
    )
    idempotency_key: str = Field(
        ...,
        min_length=8,
        max_length=64,
        description="Chave única de idempotência da intenção de pagamento (UUID).",
    )
    cartao: Optional[CartaoTokenizadoInput] = Field(
        None,
        description="Dados tokenizados do cartão (obrigatório quando metodo='cartao_credito').",
    )

    @field_validator("metodo")
    @classmethod
    def _validar_metodo(cls, v: str) -> str:
        normalizado = (v or "").strip().lower()
        aceitos = [m.value for m in PagamentoMetodoEnum]
        if normalizado not in aceitos:
            raise ValueError(f"Método '{v}' inválido. Valores aceitos: {', '.join(aceitos)}.")
        return normalizado

    @field_validator("idempotency_key")
    @classmethod
    def _validar_idempotency_key(cls, v: str) -> str:
        limpo = (v or "").strip()
        if len(limpo) < 8:
            raise ValueError("A chave de idempotência deve ter no mínimo 8 caracteres.")
        return limpo

    @model_validator(mode="after")
    def _validar_consistencia_metodo(self):
        if self.metodo == PagamentoMetodoEnum.PIX.value:
            if self.parcelas != 1:
                raise ValueError("Pagamentos via PIX permitem apenas 1 parcela (à vista).")
            if self.cartao is not None:
                raise ValueError("Dados de cartão não devem ser enviados para pagamento via PIX.")
        elif self.metodo == PagamentoMetodoEnum.CARTAO_CREDITO.value:
            if self.cartao is None:
                raise ValueError(
                    "Os dados tokenizados do cartão ('cartao') são obrigatórios para pagamento com cartão de crédito."
                )
        return self


class PagamentoRead(BaseModel):
    """Representação serializada de um pagamento e seu comprovante digital."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    orcamento_id: int
    agendamento_id: Optional[int] = None
    cliente_id: int
    professional_id: int
    valor: float
    metodo: str
    status: str
    parcelas: int
    gateway_provider: str
    gateway_txid: str
    external_reference: str
    pix_copia_e_cola: Optional[str] = None
    pix_qr_code_base64: Optional[str] = None
    pix_expira_em: Optional[datetime] = None
    cartao_ultimos_digitos: Optional[str] = None
    cartao_bandeira: Optional[str] = None
    cartao_nome_titular: Optional[str] = None
    mp_status_detail: Optional[str] = None
    motivo_recusa: Optional[str] = None
    pago_em: Optional[datetime] = None
    criado_em: datetime
    atualizado_em: Optional[datetime] = None

    @computed_field
    @property
    def valor_parcela(self) -> float:
        return round(self.valor / max(1, self.parcelas), 2)

    _utc = field_validator(
        "pix_expira_em", "pago_em", "criado_em", "atualizado_em", mode="after"
    )(_garantir_utc_pagamento)


class PagamentoRecenteResumo(BaseModel):
    """Resumo de um pagamento aprovado para o extrato do profissional (Issue #27)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    orcamento_id: int
    agendamento_id: Optional[int] = None
    cliente_nome: Optional[str] = None
    valor: float
    metodo: str
    status: str
    pago_em: Optional[datetime] = None
    gateway_txid: str


class GanhosProfissionalResumoRead(BaseModel):
    """Métricas consolidadas de faturamento e ganhos do profissional (Issue #27)."""

    model_config = ConfigDict(from_attributes=True)

    total_acumulado: float = 0.0
    ganhos_mes_atual: float = 0.0
    ganhos_semana_atual: float = 0.0
    total_atendimentos_pagos: int = 0
    ticket_medio: float = 0.0
    mes_referencia: str
    semana_referencia: str
    pagamentos_recentes: List[PagamentoRecenteResumo] = []


# ---------------------------------------------------------------------------
# Schemas de Avaliações e Comentários de Profissionais (issues #19 e #21)
# ---------------------------------------------------------------------------

AVALIACAO_COMENTARIO_MIN_CARACTERES = 3
AVALIACAO_COMENTARIO_MAX_CARACTERES = 1000


class AvaliacaoCreate(BaseModel):
    """Payload enviado pelo cliente autenticado para avaliar um profissional."""

    professional_id: int = Field(
        ...,
        gt=0,
        description="ID do profissional avaliado (deve existir, estar ativo e aprovado).",
    )
    nota: int = Field(
        ...,
        ge=1,
        le=5,
        description="Nota atribuída ao serviço prestado, de 1 a 5 estrelas.",
    )
    comentario: Optional[str] = Field(
        None,
        max_length=AVALIACAO_COMENTARIO_MAX_CARACTERES,
        description="Comentário opcional sobre a experiência com o profissional.",
    )
    agendamento_id: Optional[int] = Field(
        None,
        gt=0,
        description="ID do agendamento vinculado ao atendimento (opcional).",
    )
    orcamento_id: Optional[int] = Field(
        None,
        gt=0,
        description="ID da solicitação de orçamento vinculada ao atendimento (opcional).",
    )

    @field_validator("comentario")
    @classmethod
    def validar_comentario(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        texto = v.strip()
        if not texto:
            return None
        if len(texto) < AVALIACAO_COMENTARIO_MIN_CARACTERES:
            raise ValueError(
                f"O comentário, quando informado, deve ter pelo menos {AVALIACAO_COMENTARIO_MIN_CARACTERES} caracteres."
            )
        if "<script" in texto.lower() or "</script>" in texto.lower():
            raise ValueError("O comentário contém tags ou scripts não permitidos.")
        return texto


class AvaliacaoRead(BaseModel):
    """Avaliação serializada para o cliente autor."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    cliente_id: int = Field(..., description="Autor da avaliação (derivado do token).")
    cliente_nome: str
    professional_id: int
    professional_name: Optional[str] = None
    agendamento_id: Optional[int] = None
    orcamento_id: Optional[int] = None
    nota: int
    comentario: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AvaliacaoPublicRead(BaseModel):
    """Avaliação serializada para exibição pública no perfil do profissional."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    professional_id: int
    cliente_nome: str = Field(..., description="Nome abreviado do cliente (ex.: 'João S.').")
    nota: int
    comentario: Optional[str] = None
    created_at: datetime


class AvaliacaoDistribuicaoRead(BaseModel):
    """Contagem de avaliações por quantidade de estrelas (1 a 5)."""

    estrelas_1: int = 0
    estrelas_2: int = 0
    estrelas_3: int = 0
    estrelas_4: int = 0
    estrelas_5: int = 0


class ProfissionalAvaliacoesResumoRead(BaseModel):
    """Resumo consolidado de reputação e lista de avaliações de um profissional (issue #21)."""

    professional_id: int
    media_notas: float = Field(0.0, ge=0.0, le=5.0)
    total_avaliacoes: int = Field(0, ge=0)
    distribuicao: AvaliacaoDistribuicaoRead
    items: List[AvaliacaoPublicRead] = Field(default_factory=list)


class FavoritoClienteRead(BaseModel):
    """Profissional favoritado pelo cliente autenticado."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    cliente_id: int
    professional_id: int
    professional_name: Optional[str] = None
    professional_city: Optional[str] = None
    professional_state: Optional[str] = None
    criado_em: datetime
