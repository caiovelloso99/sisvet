from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from agenda.models import Agendamento
from clinicas.models import Clinica, Unidade, Vinculo
from prontuario.models import Atendimento, Exame, Vacina
from tutores.models import Pet, Tutor

NOME_CLINICA = "Clínica Demonstração"


class Command(BaseCommand):
    help = (
        "Cria uma clínica de demonstração com dados FICTÍCIOS (tutores, pets, agenda, "
        "atendimento, exame e vacinas) e vincula o usuário informado como dono. "
        "Não cria senhas e não apaga nenhum dado: cada execução cria uma nova clínica de demonstração."
    )

    def add_arguments(self, parser):
        parser.add_argument("--usuario", required=True, help="Nome de usuário que receberá o vínculo de dono.")

    @transaction.atomic
    def handle(self, *args, **opcoes):
        User = get_user_model()
        try:
            usuario = User.objects.get(username=opcoes["usuario"])
        except User.DoesNotExist:
            raise CommandError(
                "Usuário não encontrado. Crie um com 'manage.py createsuperuser' ou pelo admin antes."
            )

        if hasattr(usuario, "vinculo"):
            raise CommandError(
                "Este usuário já está vinculado a uma clínica (um usuário tem apenas um vínculo). "
                "Crie outro usuário com 'manage.py createsuperuser' e use-o aqui."
            )

        # Nunca apaga dados existentes (prontuário não é removido fisicamente).
        # Cada execução cria uma nova clínica de demonstração.
        clinica =Clinica.objects.create(nome=f"{NOME_CLINICA} ({timezone.now():%d/%m %H:%M})", cnpj="00.000.000/0001-00")
        Vinculo.objects.create(usuario=usuario, clinica=clinica, papel=Vinculo.Papel.DONO)
        unidade = Unidade.objects.create(
            clinica=clinica, nome="Unidade Centro", endereco="Rua Exemplo, 100", cidade="Cidade Exemplo", uf="SP"
        )

        vet = User.objects.create_user(
            username=f"demo_vet_{clinica.pk}", first_name="Ana", password=None
        )
        vet.set_unusable_password()
        vet.save()
        Vinculo.objects.create(usuario=vet, clinica=clinica, papel=Vinculo.Papel.VETERINARIO)

        tutores = [
            ("Maria Aparecida Exemplo", "(11) 90000-0001", "maria.exemplo@example.com"),
            ("Carlos Eduardo Teste", "(11) 90000-0002", "carlos.teste@example.com"),
            ("Juliana Modelo", "(11) 90000-0003", ""),
        ]
        pets = []
        for nome, telefone, email in tutores:
            tutor = Tutor.objects.create(clinica=clinica, nome=nome, telefone=telefone, email=email)
            pets.append(
                Pet.objects.create(clinica=clinica, tutor=tutor, nome=f"Pet de {nome.split()[0]}", especie=Pet.Especie.CAO, sexo="M", raca="SRD")
            )
            pets.append(
                Pet.objects.create(clinica=clinica, tutor=tutor, nome=f"Gato de {nome.split()[0]}", especie=Pet.Especie.GATO, sexo="F")
            )

        agora = timezone.localtime()
        hoje = agora.date()
        horarios = [(9, 0, 30), (9, 30, 45), (10, 30, 30), (14, 0, 30)]
        for i, (h, m, dur) in enumerate(horarios):
            inicio = agora.replace(year=hoje.year, month=hoje.month, day=hoje.day, hour=h, minute=m, second=0, microsecond=0)
            Agendamento.objects.create(
                clinica=clinica,
                unidade=unidade,
                veterinario=vet,
                pet=pets[i % len(pets)],
                inicio=inicio,
                duracao_min=dur,
                motivo=["Vacina anual", "Retorno", "Consulta", "Check-up"][i],
                status=["confirmado", "agendado", "agendado", "agendado"][i],
            )

        atendimento = Atendimento.objects.create(
            clinica=clinica,
            pet=pets[0],
            veterinario=vet,
            queixa_principal="Vômito há dois dias (dado fictício)",
            diagnostico="Gastroenterite (dado fictício)",
            conduta="Dieta leve por 3 dias (dado fictício)",
            peso_kg=12.5,
            temperatura_c=38.6,
        )
        Exame.objects.create(
            clinica=clinica,
            pet=pets[0],
            atendimento=atendimento,
            nome="Hemograma completo",
            data_coleta=date.today() - timedelta(days=5),
            laboratorio="Laboratório Exemplo",
            resultado="Resultado fictício para demonstração.",
            veterinario=vet,
        )

        hoje_d = date.today()
        Vacina.objects.create(
            clinica=clinica, pet=pets[0], nome="V10", data_aplicacao=hoje_d - timedelta(days=380),
            proxima_dose=hoje_d - timedelta(days=15), veterinario=vet, lote="DEMO-001",
        )
        Vacina.objects.create(
            clinica=clinica, pet=pets[2], nome="Antirrábica", data_aplicacao=hoje_d - timedelta(days=350),
            proxima_dose=hoje_d + timedelta(days=10), veterinario=vet, lote="DEMO-002",
        )

        self.stdout.write(self.style.SUCCESS(
            f"Clínica de demonstração criada para '{usuario.username}' (papel: dono). "
            f"{len(tutores)} tutores, {len(pets)} pets, {len(horarios)} agendamentos de hoje."
        ))
        self.stdout.write("Todos os dados são fictícios. Nenhuma senha foi criada.")
