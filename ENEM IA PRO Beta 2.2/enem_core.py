import asyncio
import base64
import io
import json
import os
import re
import time
import urllib.parse
import urllib.request
from collections import Counter

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    import edge_tts
except ImportError:
    edge_tts = None

try:
    from gtts import gTTS
except ImportError:
    gTTS = None


INEP_LEVELS = (0, 40, 80, 120, 160, 200)

DEFAULT_QUESTIONS = [
    {
        "id": 1,
        "subject": "Matemática",
        "year": "ENEM Padrão",
        "difficulty": "Média",
        "text": "Uma loja de eletrônicos aplica um desconto de 20% sobre um fone que custava R$ 250,00. Na semana seguinte, com a reposição de estoque, aplica um aumento de 20% sobre o novo preço promocional. Qual é o preço final do produto?",
        "options": {
            "A": "R$ 250,00 (volta ao preço original)",
            "B": "R$ 240,00",
            "C": "R$ 260,00",
            "D": "R$ 230,00",
        },
        "correct": "B",
        "explanation": "Após o desconto de 20%, o valor passa para 250 × 0,80 = R$ 200,00. O aumento seguinte de 20% incide sobre R$ 200,00 (não sobre R$ 250,00): 200 × 1,20 = R$ 240,00.",
    },
    {
        "id": 2,
        "subject": "Matemática",
        "year": "ENEM Padrão",
        "difficulty": "Fácil",
        "text": "Para instalar uma rampa de acessibilidade em uma escola, o engenheiro projetou um triângulo retângulo cujos catetos medem 6 m (base) e 8 m (comprimento horizontal equivalente em escala). Qual é a medida da hipotenusa correspondente?",
        "options": {"A": "14 m", "B": "12 m", "C": "10 m", "D": "48 m"},
        "correct": "C",
        "explanation": "Pelo Teorema de Pitágoras (h² = a² + b²): h² = 6² + 8² = 36 + 64 = 100. Extraindo a raiz quadrada, h = 10 m.",
    },
    {
        "id": 3,
        "subject": "Matemática",
        "year": "ENEM Padrão",
        "difficulty": "Média",
        "text": "Em uma turma de 40 estudantes que farão o ENEM, 24 estudam Redação à noite, 18 estudam Matemática à noite e 10 estudam ambas as disciplinas nesse turno. Escolhendo-se ao acaso um estudante dessa turma, qual a probabilidade de ele NÃO estudar nenhuma das duas à noite?",
        "options": {"A": "15%", "B": "20%", "C": "25%", "D": "30%"},
        "correct": "B",
        "explanation": "Pelo princípio da inclusão-exclusão: 24 + 18 - 10 = 32 estudam pelo menos uma disciplina à noite. Logo, 40 - 32 = 8 não estudam nenhuma. 8/40 = 0,20 = 20%.",
    },
    {
        "id": 4,
        "subject": "Matemática",
        "year": "ENEM Padrão",
        "difficulty": "Média",
        "text": "Um aplicativo de entregas cobra uma taxa fixa de R$ 6,00 por corrida mais R$ 2,50 por quilômetro rodado. Se um cliente pagou R$ 26,00 por uma entrega, qual foi a distância percorrida?",
        "options": {"A": "6 km", "B": "8 km", "C": "10 km", "D": "12 km"},
        "correct": "B",
        "explanation": "A função custo é C(x) = 6 + 2,5x. Igualando a 26: 6 + 2,5x = 26 -> 2,5x = 20 -> x = 8 km.",
    },
    {
        "id": 5,
        "subject": "Física",
        "year": "ENEM Padrão",
        "difficulty": "Fácil",
        "text": "Durante um teste de frenagem em pista reta, um automóvel de massa 1.000 kg sofre uma aceleração escalar constante de módulo 2 m/s². Desprezando resistências externas, qual é a intensidade da força resultante sobre o veículo?",
        "options": {"A": "500 N", "B": "1.000 N", "C": "2.000 N", "D": "4.000 N"},
        "correct": "C",
        "explanation": "Pela Segunda Lei de Newton (F = m · a): multiplicamos a massa (1.000 kg) pela aceleração (2 m/s²), obtendo F = 2.000 N.",
    },
    {
        "id": 6,
        "subject": "Física",
        "year": "ENEM Padrão",
        "difficulty": "Média",
        "text": "Um chuveiro elétrico possui potência nominal de 5.500 W e funciona ligado durante 10 minutos por dia. Qual é o consumo diário aproximado de energia elétrica desse aparelho em kWh?",
        "options": {
            "A": "5,5 kWh",
            "B": "0,92 kWh",
            "C": "55 kWh",
            "D": "0,55 kWh",
        },
        "correct": "B",
        "explanation": "Converta 5.500 W para 5,5 kW e 10 minutos para 10/60 h (1/6 h). Assim, E = P · Δt = 5,5 × (1/6) ≈ 0,92 kWh.",
    },
    {
        "id": 7,
        "subject": "Física",
        "year": "ENEM Padrão",
        "difficulty": "Média",
        "text": "Ao utilizar um espelho retrovisor convexo em um veículo, o motorista observa imagens dos carros atrás com campo visual ampliado. Essa vantagem ocorre porque o espelho convexo conjuga, para objetos reais, imagens sempre:",
        "options": {
            "A": "Reais, invertidas e maiores que o objeto",
            "B": "Virtuais, direitas e menores que o objeto",
            "C": "Reais, direitas e do mesmo tamanho",
            "D": "Virtuais, invertidas e maiores que o objeto",
        },
        "correct": "B",
        "explanation": "Espelhos convexos formam apenas imagens virtuais, direitas (não invertidas) e menores, o que amplia o campo visual do motorista.",
    },
    {
        "id": 8,
        "subject": "Química",
        "year": "ENEM Padrão",
        "difficulty": "Média",
        "text": "A queima de combustíveis fósseis com alto teor de enxofre libera SO₂ na atmosfera, que se oxida e reage com a água da chuva formando H₂SO₄. Esse fenômeno ambiental provoca principalmente:",
        "options": {
            "A": "Inversão térmica imediata nos oceanos",
            "B": "Acidificação do solo e corrosão de monumentos pela chuva ácida",
            "C": "Aumento direto da camada de ozônio estratosférica",
            "D": "Neutralização completa do pH dos rios",
        },
        "correct": "B",
        "explanation": "Óxidos de enxofre (SO₂/SO₃) reagem com a umidade formando ácido sulfúrico (H₂SO₄), reduzindo o pH da chuva e causando acidificação de solos, águas e corrosão de estruturas calcárias e metálicas.",
    },
    {
        "id": 9,
        "subject": "Química",
        "year": "ENEM Padrão",
        "difficulty": "Fácil",
        "text": "Em um laboratório escolar, um estudante adicionou 500 mL de água pura a 500 mL de uma solução aquosa de NaCl de concentração 2 mol/L. Qual passou a ser a concentração molar final da solução?",
        "options": {"A": "4,0 mol/L", "B": "2,0 mol/L", "C": "1,0 mol/L", "D": "0,5 mol/L"},
        "correct": "C",
        "explanation": "Na diluição, C₁ · V₁ = C₂ · V₂. Logo: 2 × 0,5 = C₂ × 1,0 -> C₂ = 1,0 mol/L (dobrar o volume reduz a concentração à metade).",
    },
    {
        "id": 10,
        "subject": "Biologia",
        "year": "ENEM Padrão",
        "difficulty": "Fácil",
        "text": "Em células musculares humanas submetidas a esforço aeróbico intenso, qual organela citoplasmática é a principal responsável pela produção de ATP por meio do ciclo de Krebs e da cadeia respiratória?",
        "options": {"A": "Lisossomo", "B": "Mitocôndria", "C": "Complexo de Golgi", "D": "Ribossomo"},
        "correct": "B",
        "explanation": "A mitocôndria realiza o ciclo de Krebs e a fosforilação oxidativa, sendo a principal geradora de ATP nas células eucariontes.",
    },
    {
        "id": 11,
        "subject": "Biologia",
        "year": "ENEM Padrão",
        "difficulty": "Média",
        "text": "Na síntese de proteínas celulares, qual molécula é transcrita a partir do DNA no núcleo e transporta a sequência de códons até os ribossomos no citoplasma?",
        "options": {
            "A": "RNA mensageiro (RNAm)",
            "B": "Lipídio de membrana",
            "C": "Glicogênio hepático",
            "D": "Enzima lisossômica",
        },
        "correct": "A",
        "explanation": "O RNA mensageiro (RNAm) é sintetizado na transcrição e leva a informação genética do núcleo até os ribossomos para a tradução em proteínas.",
    },
    {
        "id": 12,
        "subject": "Biologia",
        "year": "ENEM Padrão",
        "difficulty": "Média",
        "text": "O despejo contínuo de esgoto doméstico rico em nitrogênio e fósforo em um lago urbano pode provocar proliferação excessiva de algas na superfície, bloqueando a luz e reduzindo o oxigênio dissolvido. Esse processo é denominado:",
        "options": {"A": "Magnificação trófica", "B": "Eutrofização", "C": "Desertificação", "D": "Nitrificação simbiótica"},
        "correct": "B",
        "explanation": "A eutrofização ocorre pelo excesso de nutrientes (N e P) na água, causando floração de algas, decomposição aeróbica intensa e mortandade de peixes por hipóxia.",
    },
    {
        "id": 13,
        "subject": "História",
        "year": "ENEM Padrão",
        "difficulty": "Fácil",
        "text": "A Consolidação das Leis do Trabalho (CLT), promulgada em 1º de maio de 1943, reuniu direitos trabalhistas urbanos no Brasil durante qual período político?",
        "options": {
            "A": "República Velha (Política do Café com Leite)",
            "B": "Estado Novo (Governo Getúlio Vargas)",
            "C": "Regime Militar (1964–1985)",
            "D": "Segundo Reinado (Dom Pedro II)",
        },
        "correct": "B",
        "explanation": "A CLT foi promulgada em 1943 durante o Estado Novo (1937–1945), fase ditatorial do governo de Getúlio Vargas.",
    },
    {
        "id": 14,
        "subject": "História",
        "year": "ENEM Padrão",
        "difficulty": "Fácil",
        "text": "Qual movimento intelectual europeu do século XVIII defendeu o uso da razão científica, as liberdades individuais e a separação dos poderes como crítica ao Antigo Regime absolutista?",
        "options": {
            "A": "Mercantilismo",
            "B": "Feudalismo",
            "C": "Iluminismo",
            "D": "Escolástica medieval",
        },
        "correct": "C",
        "explanation": "O Iluminismo (Século das Luzes), com pensadores como Montesquieu, Voltaire e John Locke, defendeu a razão e a limitação do poder absolutista.",
    },
    {
        "id": 15,
        "subject": "História",
        "year": "ENEM Padrão",
        "difficulty": "Média",
        "text": "Embora a Lei Áurea (1888) tenha extinguido formalmente a escravidão no Brasil, a ausência de políticas públicas de inclusão educacional, fundiária e trabalhista resultou historicamente em:",
        "options": {
            "A": "Distribuição imediata de terras agrícolas aos libertos",
            "B": "Marginalização socioeconômica persistente da população negra",
            "C": "Pleno acesso dos ex-escravizados ao voto censitário em 1889",
            "D": "Substituição total do trabalho livre pelo trabalho servil",
        },
        "correct": "B",
        "explanation": "Sem reforma agrária, indenização ou acesso à educação, grande parte da população negra liberta foi empurrada para trabalhos precários e periferias urbanas.",
    },
    {
        "id": 16,
        "subject": "Geografia",
        "year": "ENEM Padrão",
        "difficulty": "Fácil",
        "text": "O rápido crescimento das metrópoles brasileiras na segunda metade do século XX, acompanhado de favelização e déficit de saneamento, esteve diretamente associado a qual processo?",
        "options": {
            "A": "Êxodo rural acelerado pela industrialização urbana",
            "B": "Reforma agrária ampla e fixação no campo",
            "C": "Desindustrialização completa do Sudeste em 1950",
            "D": "Queda acentuada da natalidade já em 1940",
        },
        "correct": "A",
        "explanation": "A industrialização concentrou empregos nas cidades e a mecanização agrícola expulsou trabalhadores rurais, gerando urbanização acelerada sem infraestrutura suficiente.",
    },
    {
        "id": 17,
        "subject": "Geografia",
        "year": "ENEM Padrão",
        "difficulty": "Fácil",
        "text": "Conhecido como o 'berço das águas' por abrigar nascentes de grandes bacias hidrográficas brasileiras, qual bioma apresenta árvores de troncos retorcidos, casca grossa e raízes profundas adaptadas ao fogo natural?",
        "options": {"A": "Caatinga", "B": "Pampa", "C": "Cerrado", "D": "Manguezal"},
        "correct": "C",
        "explanation": "O Cerrado possui vegetação adaptada ao clima tropical sazonal e às queimadas naturais, além de alimentar bacias como São Francisco, Tocantins-Araguaia e Paraná.",
    },
    {
        "id": 18,
        "subject": "Português",
        "year": "ENEM Padrão",
        "difficulty": "Fácil",
        "text": "Assinale a alternativa em que o emprego da vírgula e da crase está TOTALMENTE adequado à norma-padrão da língua portuguesa:",
        "options": {
            "A": "Os estudantes, chegaram à escola muito cedo.",
            "B": "Fui à biblioteca ontem, mas voltei antes das 18h.",
            "C": "Entreguei o caderno à ela na segunda-feira.",
            "D": "Portanto é fundamental revisar à partir de hoje.",
        },
        "correct": "B",
        "explanation": "Em 'Fui à biblioteca ontem, mas voltei...', há crase obrigatória antes de 'biblioteca' e vírgula correta antes da conjunção adversativa 'mas'. Não se separa sujeito de verbo (A), não há crase antes de pronome pessoal (C) nem antes de verbo (D).",
    },
    {
        "id": 19,
        "subject": "Português",
        "year": "ENEM Padrão",
        "difficulty": "Média",
        "text": "No período 'Embora os investimentos em ciência tenham crescido nos últimos anos, muitos pesquisadores ainda enfrentam falta de verbas', a oração iniciada por 'Embora' estabelece relação semântica de:",
        "options": {"A": "Causa", "B": "Consequência", "C": "Concessão", "D": "Finalidade"},
        "correct": "C",
        "explanation": "'Embora' é uma conjunção subordinativa concessiva, pois apresenta um fato contrário que não impede a ocorrência da oração principal.",
    },
    {
        "id": 20,
        "subject": "Português",
        "year": "ENEM Padrão",
        "difficulty": "Média",
        "text": "Em uma campanha de saúde pública, o cartaz traz a frase: 'Vacine-se hoje: proteger sua família é um ato de cuidado coletivo'. A função da linguagem predominante no comando verbal 'Vacine-se hoje' é:",
        "options": {
            "A": "Metalinguística, pois explica o código verbal",
            "B": "Conativa (apelativa), pois busca persuadir o interlocutor à ação",
            "C": "Fática, pois apenas testa o canal de comunicação",
            "D": "Poética, pois prioriza rimas e métrica",
        },
        "correct": "B",
        "explanation": "O uso do modo imperativo ('Vacine-se') direciona a mensagem ao receptor para convencê-lo a agir, característica central da função conativa ou apelativa.",
    },
]

def build_question_feedback(
    question: dict,
    selected: str,
    tone: str = "calmo",
    age_verified_16: bool = False,
    email_verified: bool = False,
) -> dict:
    correct = question["correct"]
    is_correct = selected == correct
    exp = question.get("explanation", "")
    effective_tone = "rigido" if (tone == "rigido" and age_verified_16 and email_verified) else "calmo"

    if effective_tone == "rigido":
        if is_correct:
            msg = (
                f"Aí sim! Mandou muito bem marcando a letra {selected}! "
                f"Raciocínio afiado de quem está estudando de verdade. {exp}"
            )
        else:
            msg = (
                f"Que vacilo feio! Você marcou {selected} (\"{question['options'][selected]}\"), "
                f"mas a resposta certa é {correct} (\"{question['options'][correct]}\")! "
                f"Para de chutar sem ler o enunciado direito e presta atenção: {exp}"
            )
    else:
        if is_correct:
            msg = (
                f"Parabéns! Você mandou muito bem na alternativa {selected} e acertou! "
                f"Continue nesse ritmo. Explicação: {exp}"
            )
        else:
            msg = (
                f"Tudo bem, faz parte do treino! Você escolheu a letra {selected} (\"{question['options'][selected]}\"), "
                f"mas a alternativa correta é a letra {correct} (\"{question['options'][correct]}\"). "
                f"Veja com calma como resolver: {exp}"
            )
    return {
        "is_correct": is_correct,
        "correct": correct,
        "tone_used": effective_tone,
        "feedback": msg,
    }


def _snap_inep_level(raw_score: float) -> int:
    clamped = max(0.0, min(200.0, raw_score))
    return min(INEP_LEVELS, key=lambda lvl: abs(lvl - clamped))


def _performance_level_label(total: int) -> str:
    if total >= 900:
        return "Excelente"
    if total >= 760:
        return "Muito Bom"
    if total >= 600:
        return "Bom"
    if total >= 400:
        return "Regular"
    return "Insuficiente"


def _find_verbatim_excerpt(text: str, start: int, end: int, pad: int = 18) -> str:
    lo = max(0, start - pad)
    hi = min(len(text), end + pad)
    snippet = text[lo:hi].strip()
    return snippet


def detect_linguistic_errors(text: str) -> list[dict]:
    """
    Analisa o texto integralmente e retorna apenas erros reais com trechos
    verificados literalmente no texto original do estudante.
    """
    errors: list[dict] = []
    seen_keys: set[tuple[str, str]] = set()

    def add_err(category: str, excerpt: str, problem: str, explanation: str, correction: str, rule: str):
        excerpt_clean = excerpt.strip()
        if not excerpt_clean or excerpt_clean not in text:
            return
        key = (category, excerpt_clean)
        if key in seen_keys:
            return
        seen_keys.add(key)
        errors.append({
            "category": category,
            "excerpt": excerpt_clean,
            "problem": problem,
            "explanation": explanation,
            "correction": correction,
            "grammar_rule": rule,
        })

    # 1. Ortografia
    spelling_rules = [
        (r"\bconcerteza\b", "Ortografia", "Grafia incorreta de locução adverbial", "A expressão é formada por preposição + substantivo e deve ser escrita separada.", "com certeza", "Ortografia oficial (Acordo Ortográfico): 'com certeza' escreve-se em duas palavras."),
        (r"\bmenas\b", "Ortografia", "Uso de palavra inexistente na norma padrão", "'Menas' não existe como advérbio ou pronome invariável; usa-se sempre 'menos'.", "menos", "Invariabilidade do advérbio 'menos' na língua portuguesa."),
        (r"\bimpecilho\b", "Ortografia", "Troca de vogal na grafia", "A grafia correta da palavra começa com 'e', e não com 'i'.", "empecilho", "Ortografia oficial: 'empecilho' (com 'e')."),
        (r"\bprevilégio\b", "Ortografia", "Troca de vogal átona", "A palavra deriva de 'privo' e mantém o 'i' na primeira sílaba.", "privilégio", "Ortografia oficial: 'privilégio'."),
        (r"\bbeneficiente\b", "Ortografia", "Acréscimo indevido de letra", "A grafia culta correta não possui o segundo 'i' após o 'c'.", "beneficente", "Ortografia oficial: 'beneficente'."),
        (r"\banalizar\b", "Ortografia", "Uso incorreto de 'z' em vez de 's'", "O verbo deriva do substantivo 'análise', mantendo o 's' do radical.", "analisar", "Derivação sufixal: palavras com 's' no radical mantêm 's' ao formar verbos em '-isar'."),
        (r"\bexessão\b", "Ortografia", "Omissão de letra em dígrafo", "A palavra correta exige 'xc' e 'ç'.", "exceção", "Ortografia oficial: 'exceção'."),
        (r"\bpor\s+isso\s+que\b", "Coesão", "Construção redundante na escrita formal", "Em textos dissertativos, prefira 'por isso' sem o 'que' expletivo.", "por isso", "Economia e formalidade da norma culta escrita."),
    ]
    for pat, cat, prob, exp, corr, rule in spelling_rules:
        for m in re.finditer(pat, text, re.IGNORECASE):
            add_err(cat, m.group(0), prob, exp, corr, rule)

    # 2. Crase
    crase_rules = [
        (r"\bà\s+(partir|fazer|ser|ter|estudar|buscar|combater|ele|ela|eles|elas|todos|cada|alguém)\b",
         "Crase", "Uso indevido de crase antes de verbo ou pronome",
         "Não ocorre crase antes de verbos no infinitivo nem antes de pronomes masculinos ou indefinidos.",
         "Use 'a' sem acento grave (ex.: 'a partir', 'a ele').",
         "Regra geral da crase: só há crase quando há fusão de preposição 'a' + artigo feminino 'a(s)'."),
        (r"\bà\s+medida\s+que\b", "Crase", "Locução conjuntiva correta — verificação", "", "", ""),
        (r"\ba\s+medida\s+que\b",
         "Crase", "Ausência de crase em locução conjuntiva proporcional",
         "A locução 'à medida que' (no sentido de 'à proporção que') leva acento indicativo de crase.",
         "à medida que",
         "Crase obrigatória em locuções conjuntivas e prepositivas femininas (à medida que, à custa de)."),
    ]
    for pat, cat, prob, exp, corr, rule in crase_rules:
        if not exp:
            continue
        for m in re.finditer(pat, text, re.IGNORECASE):
            add_err(cat, m.group(0), prob, exp, corr, rule)

    # 3. Concordância verbal e nominal
    conc_rules = [
        (r"\bhouveram\b", "Concordância", "Flexão indevida do verbo 'haver' impessoal",
         "Quando 'haver' significa 'existir' ou 'acontecer', ele é impessoal e permanece sempre no singular.",
         "houve",
         "Concordância verbal: verbo 'haver' impessoal fica obrigatoriamente na 3ª pessoa do singular."),
        (r"\bfazem\s+\d+\s+(anos|meses|dias)\b", "Concordância", "Flexão indevida do verbo 'fazer' indicando tempo",
         "O verbo 'fazer' indicando tempo decorrido é impessoal e deve ficar no singular.",
         "faz (no singular)",
         "Concordância verbal: verbos impessoais de tempo decorrido permanecem no singular."),
        (r"\b(os|as)\s+(problema|questão|pessoa|jovem|escola|medida)\b", "Concordância",
         "Divergência de número entre artigo e substantivo",
         "O artigo no plural exige que o substantivo correspondente também esteja no plural.",
         "Flexione ambos no plural (ex.: 'os problemas', 'as escolas').",
         "Concordância nominal: artigo e substantivo concordam em gênero e número."),
    ]
    for pat, cat, prob, exp, corr, rule in conc_rules:
        for m in re.finditer(pat, text, re.IGNORECASE):
            add_err(cat, m.group(0), prob, exp, corr, rule)

    # 4. Vírgulas & Pontuação
    for conn in ["Portanto", "Além disso", "Entretanto", "Contudo", "Todavia", "Ademais", "Dessa forma", "Nesse sentido", "Primeiramente", "Em suma"]:
        for m in re.finditer(rf"(?:^|[.!?]\s+)({re.escape(conn)})\s+(?![,])", text):
            raw_slice = text[m.start(1):min(len(text), m.end(1) + 18)]
            add_err(
                "Vírgula",
                raw_slice,
                f"Ausência de vírgula após o conectivo '{conn}'",
                f"Conectivos e advérbios deslocados no início do período devem ser isolados por vírgula.",
                f"{conn}, ...",
                "Pontuação: adjuntos adverbiais e conectivos deslocados no início da frase exigem vírgula."
            )

    for m in re.finditer(
        r"\b(O governo|A sociedade|Os alunos|O Brasil|A população|As pessoas|O Estado|A escola|Isso|Ela|Ele),\s+(é|são|deve|devem|precisa|precisam|tem|têm|foi|foram|faz|fazem)\b",
        text,
        re.IGNORECASE,
    ):
        add_err(
            "Vírgula",
            m.group(0),
            "Separação indevida entre sujeito e verbo por vírgula",
            "Não se coloca vírgula única separando o sujeito do seu verbo na ordem direta.",
            m.group(0).replace(",", ""),
            "Pontuação: é proibido separar sujeito e predicado (verbo) com apenas uma vírgula."
        )

    for m in re.finditer(r"([a-zà-ú0-9]+\s+(?:mas|porém|contudo|todavia)\s+[a-zà-ú0-9]+)", text, re.IGNORECASE):
        seg = m.group(1)
        # Check the character right before the conjunction isn't already a comma/period
        start_idx = m.start(1)
        conj_m = re.search(r"\b(mas|porém|contudo|todavia)\b", seg, re.IGNORECASE)
        if conj_m and start_idx + conj_m.start() > 0:
            before = text[:start_idx + conj_m.start()].rstrip()
            if before and before[-1] not in ",.;:!?":
                add_err(
                    "Vírgula",
                    seg,
                    f"Ausência de vírgula antes da conjunção '{conj_m.group(1)}'",
                    f"Orações coordenadas adversativas introduzidas por '{conj_m.group(1)}' devem ser precedidas de vírgula.",
                    seg[:conj_m.start()].rstrip() + ", " + seg[conj_m.start():],
                    "Pontuação: usa-se vírgula antes de conjunções adversativas (mas, porém, contudo, todavia)."
                )

    for m in re.finditer(r"\S+\s+[,.;:!?]", text):
        add_err(
            "Pontuação",
            m.group(0),
            "Espaço em branco antes do sinal de pontuação",
            "Na escrita formal, sinais de pontuação vêm imediatamente colados à palavra anterior.",
            re.sub(r"\s+([,.;:!?])", r"\1", m.group(0)),
            "Convenção tipográfica da língua portuguesa."
        )

    paragraphs = [p.strip() for p in text.splitlines() if p.strip()]
    for idx, p in enumerate(paragraphs, start=1):
        if len(p) >= 20 and not re.search(r"[.!?]$", p):
            tail = p[-28:] if len(p) > 28 else p
            add_err(
                "Pontuação",
                tail,
                f"Parágrafo {idx} sem ponto final",
                "Todo parágrafo deve ser encerrado com ponto final (ou outro sinal de fechamento adequado).",
                tail + ".",
                "Pontuação: encerramento obrigatório de períodos e parágrafos."
            )

    # 5. Formalidade & Oralidade
    informal_rules = [
        (r"\ba\s+gente\b", "Formalidade", "Uso de expressão coloquial ('a gente')",
         "Na dissertação do ENEM, prefira construções impessoais ou em 3ª pessoa.",
         "a sociedade / os cidadãos / observa-se",
         "Adequação lexical: a modalidade formal exige distanciamento e impessoalidade."),
        (r"\bagente\s+(precisa|deve|vai|tem|faz|percebe|vê)\b", "Formalidade",
         "Confusão entre 'agente' e 'a gente' + informalidade",
         "'Agente' significa quem pratica uma ação; além disso, evite 'a gente' na redação do ENEM.",
         "a sociedade / o Estado / os cidadãos",
         "Ortografia e registro formal da língua portuguesa."),
        (r"\b(pra|pro|né|tipo assim|tá|coisa|coisas)\b", "Formalidade",
         "Uso de marca de oralidade ou termo vago",
         "Expressões coloquiais ou palavras genéricas reduzem a precisão vocabular exigida na Competência 1.",
         "Substitua por termos formais (ex.: 'para', 'aspecto', 'fator', 'fenômeno').",
         "Registro formal da modalidade escrita padrão."),
    ]
    for pat, cat, prob, exp, corr, rule in informal_rules:
        for m in re.finditer(pat, text, re.IGNORECASE):
            add_err(cat, m.group(0), prob, exp, corr, rule)

    # 6. Repetição de palavras (>= 5 letras, aparecendo >= 4 vezes)
    stop_words = {"sobre", "entre", "muito", "todos", "todas", "forma", "ainda", "assim", "porque", "brasil", "social", "pública", "público"}
    tokens = re.findall(r"\b[a-zà-ú]{5,}\b", text.lower())
    counts = Counter(t for t in tokens if t not in stop_words)
    for word, cnt in counts.most_common(3):
        if cnt >= 4:
            m = re.search(rf"\b{re.escape(word)}\b", text, re.IGNORECASE)
            if m:
                snippet = _find_verbatim_excerpt(text, m.start(), m.end(), pad=12)
                add_err(
                    "Repetição de Palavras",
                    snippet,
                    f"Repetição excessiva do termo '{word}' ({cnt} vezes)",
                    "Repetir o mesmo vocábulo diversas vezes empobrece a coesão referencial.",
                    f"Substitua parte das ocorrências de '{word}' por sinônimos ou pronomes.",
                    "Competência 4 (Coesão): uso variado de recursos de referenciação."
                )

    # 7. Frases longas/confusas (> 48 palavras sem ponto final)
    for sent in re.split(r"[.!?]+", text):
        s_clean = sent.strip()
        w_count = len(s_clean.split())
        if w_count > 48:
            excerpt = " ".join(s_clean.split()[:10]) + "..."
            # Verify substring up to "..." is in text
            head = " ".join(s_clean.split()[:8])
            if head in text:
                add_err(
                    "Frase Confusa",
                    head,
                    f"Período muito longo ({w_count} palavras sem pausa final)",
                    "Períodos excessivamente extensos dificultam a clareza e aumentam o risco de erros de coesão.",
                    "Divida este período em duas frases mais objetivas usando ponto final.",
                    "Clareza e organização sintática (Competências 1 e 4)."
                )

    # 8. Argumentos pouco desenvolvidos (parágrafos internos muito curtos, quando houver >= 3 parágrafos)
    if len(paragraphs) >= 3:
        for idx in range(1, len(paragraphs) - 1):
            p = paragraphs[idx]
            pw = len(p.split())
            if 10 <= pw < 35:
                head = " ".join(p.split()[:7])
                if head in text:
                    add_err(
                        "Argumento Pouco Desenvolvido",
                        head,
                        f"Parágrafo {idx + 1} curto ({pw} palavras)",
                        "Parágrafos de desenvolvimento curtos costumam apresentar a ideia sem aprofundamento ou exemplificação.",
                        "Desenvolva a causa, a consequência e um exemplo ou repertório sociocultural.",
                        "Competência 3: seleção, relação e interpretação de argumentos."
                    )

    return errors


def analyze_essay(text: str, theme: str = "", tone: str = "calmo", api_key: str = "", age_verified_16: bool = False, email_verified: bool = False) -> dict:
    clean_text = text.strip()
    paragraphs = [p.strip() for p in clean_text.splitlines() if p.strip()]
    words = [w for w in clean_text.split() if w]
    word_count = len(words)
    para_count = len(paragraphs)

    errors = detect_linguistic_errors(clean_text)

    # Contagem por categoria para cálculo justo e transparente na escala INEP (0, 40, 80, 120, 160, 200)
    grammar_err_count = sum(1 for e in errors if e["category"] in ("Ortografia", "Crase", "Concordância", "Vírgula", "Pontuação", "Formalidade"))
    cohesion_err_count = sum(1 for e in errors if e["category"] in ("Coesão", "Repetição de Palavras", "Frase Confusa"))

    # C1: Norma padrão
    c1_raw = 200 - grammar_err_count * 24
    if word_count < 60:
        c1_raw = min(c1_raw, 120)
    c1 = _snap_inep_level(c1_raw)

    # C2: Compreensão do tema e texto dissertativo-argumentativo
    theme_tokens = [t.lower() for t in re.findall(r"\b[a-zà-ú]{4,}\b", theme)] if theme else []
    theme_hits = sum(1 for t in set(theme_tokens) if t in clean_text.lower())
    c2_raw = 80
    if word_count >= 180 and para_count >= 3:
        c2_raw = 180 if (not theme_tokens or theme_hits >= 2) else 140
    elif word_count >= 100:
        c2_raw = 140 if (not theme_tokens or theme_hits >= 1) else 100
    elif word_count >= 50:
        c2_raw = 100
    else:
        c2_raw = 40
    c2 = _snap_inep_level(c2_raw)

    # C3: Seleção e organização de argumentos
    has_repertoire = bool(re.search(r"(segundo|conforme|de acordo com|constituição|história|sociólogo|filósofo|ibge|onu|dados)", clean_text, re.IGNORECASE))
    c3_raw = 80
    if word_count >= 180 and para_count >= 3:
        c3_raw = 180 if has_repertoire else 160
    elif word_count >= 110:
        c3_raw = 120
    elif word_count >= 50:
        c3_raw = 80
    else:
        c3_raw = 40
    if any(e["category"] == "Argumento Pouco Desenvolvido" for e in errors):
        c3_raw = min(c3_raw, 120)
    c3 = _snap_inep_level(c3_raw)

    # C4: Coesão e mecanismos linguísticos
    connectors_found = re.findall(
        r"\b(portanto|além disso|entretanto|contudo|todavia|ademais|dessa forma|nesse sentido|assim|logo|consequentemente|primeiramente|em suma)\b",
        clean_text,
        re.IGNORECASE,
    )
    unique_conn = len(set(c.lower() for c in connectors_found))
    c4_raw = 80 + min(100, unique_conn * 28) - cohesion_err_count * 20
    if word_count < 60:
        c4_raw = min(c4_raw, 80)
    c4 = _snap_inep_level(c4_raw)

    # C5: Proposta de intervenção (5 elementos: agente, ação, meio/modo, finalidade, detalhamento)
    has_agent = bool(re.search(r"\b(governo|ministério|estado|escola|escolas|mídia|sociedade|família|poder público|ong|prefeitura)\b", clean_text, re.IGNORECASE))
    has_action = bool(re.search(r"\b(deve|devem|precisa|cabe|promover|criar|ampliar|implementar|investir|garantir|realizar)\b", clean_text, re.IGNORECASE))
    has_means = bool(re.search(r"\b(por meio de|através de|mediante|com o uso de|a partir de|via)\b", clean_text, re.IGNORECASE))
    has_purpose = bool(re.search(r"\b(a fim de|para que|com o objetivo de|com intuito de|visando)\b", clean_text, re.IGNORECASE))
    c5_elements = sum([has_agent, has_action, has_means, has_purpose])
    if word_count < 50:
        c5 = 40 if has_agent else 0
    else:
        c5 = _snap_inep_level(c5_elements * 45)

    total = c1 + c2 + c3 + c4 + c5
    level_label = _performance_level_label(total)

    sample_first = paragraphs[0][:95] + ("..." if len(paragraphs[0]) > 95 else "") if paragraphs else ""
    sample_last = paragraphs[-1][:95] + ("..." if len(paragraphs[-1]) > 95 else "") if paragraphs else ""

    competencies = [
        {
            "id": "C1",
            "name": "Competência 1: Domínio da norma padrão",
            "score": c1,
            "max": 200,
            "justification": (
                f"Foram identificados {grammar_err_count} desvios gramaticais/ortográficos ou de pontuação no texto analisado."
                if grammar_err_count
                else "O texto manteve boa adequação à modalidade escrita formal, sem desvios recorrentes detectados."
            ),
            "positives": ["Uso predominante de estrutura frasal compreensível."] if word_count >= 50 else ["Início de construção textual."],
            "negatives": [f"{grammar_err_count} ocorrências de pontuação, vírgula, crase, ortografia ou formalidade."] if grammar_err_count else [],
            "to_improve": ["Revisar vírgulas após conectivos, crase e concordância antes de finalizar o texto."] if grammar_err_count else ["Manter atenção aos detalhes de pontuação para buscar 200 pontos."],
            "examples_from_text": [e["excerpt"] for e in errors[:2]] if errors else ([sample_first] if sample_first else []),
            "recommendations": ["Leia o texto em voz alta na revisão para identificar pausas de vírgula e falta de ponto final."],
        },
        {
            "id": "C2",
            "name": "Competência 2: Compreensão do tema e gênero",
            "score": c2,
            "max": 200,
            "justification": f"Texto com {word_count} palavras distribuídas em {para_count} parágrafo(s) identificado(s), avaliado quanto à estrutura dissertativo-argumentativa e abordagem temática.",
            "positives": ["Presença de recorte temático relacionado à proposta." if theme_hits > 0 or not theme else "Tentativa de abordagem do tema."],
            "negatives": ["Extensão reduzida para aprofundamento dissertativo completo."] if word_count < 150 else [],
            "to_improve": ["Expandir o texto para sustentar tese, argumentação e repertório sociocultural pertinente." if word_count < 180 else "Aprofundar a relação entre repertório e tese."],
            "examples_from_text": [sample_first] if sample_first else [],
            "recommendations": ["Apresente a tese com clareza já no primeiro parágrafo e retome palavras-chave do tema."],
        },
        {
            "id": "C3",
            "name": "Competência 3: Seleção e organização dos argumentos",
            "score": c3,
            "max": 200,
            "justification": "Avaliação da consistência argumentativa, relação entre causa e consequência e uso de fundamentação.",
            "positives": ["Uso de marcas de fundamentação/repertório." if has_repertoire else "Organização sequencial de ideias."],
            "negatives": ["Ausência de citações, dados ou repertório explícito de apoio."] if not has_repertoire else [],
            "to_improve": ["Fundamentar cada argumento com causas, consequências e um repertório produtivo (histórico, filosófico ou dado oficial)."],
            "examples_from_text": [paragraphs[1][:95] + ("..." if len(paragraphs[1]) > 95 else "")] if len(paragraphs) > 1 else ([sample_first] if sample_first else []),
            "recommendations": ["Para cada parágrafo argumentativo, explique o porquê do problema e qual impacto ele gera na sociedade."],
        },
        {
            "id": "C4",
            "name": "Competência 4: Coesão e mecanismos linguísticos",
            "score": c4,
            "max": 200,
            "justification": f"Foram identificados {unique_conn} conectivo(s) argumentativo(s) distinto(s) e {cohesion_err_count} apontamento(s) de repetição/coesão.",
            "positives": [f"Uso de conectivos como {', '.join(list(dict.fromkeys(c.lower() for c in connectors_found))[:3])}."] if connectors_found else ["Encadeamento básico de frases."],
            "negatives": ["Pouca variedade de operadores argumentativos."] if unique_conn < 2 else [],
            "to_improve": ["Variar conectivos entre os parágrafos (Além disso, Nesse sentido, Portanto) e evitar repetição excessiva de palavras."],
            "examples_from_text": [e["excerpt"] for e in errors if e["category"] in ("Repetição de Palavras", "Coesão")][:2] or ([sample_first] if sample_first else []),
            "recommendations": ["Inicie cada parágrafo de desenvolvimento e a conclusão com um operador argumentativo adequado."],
        },
        {
            "id": "C5",
            "name": "Competência 5: Proposta de intervenção",
            "score": c5,
            "max": 200,
            "justification": f"Foram identificados {c5_elements} de 4 elementos estruturais centrais (agente, ação, meio/modo e finalidade).",
            "positives": ["Presença de agente interventor e ação proposta."] if (has_agent and has_action) else ["Tentativa de encerramento propositivo."],
            "negatives": [
                item for item, ok in [
                    ("Faltou especificar claramente o meio/modo de execução ('por meio de...').", has_means),
                    ("Faltou explicitar a finalidade ('a fim de...' / 'para que...').", has_purpose),
                    ("Faltou definir um agente responsável claro (ex.: Ministério da Educação, Estado).", has_agent),
                ] if not ok
            ],
            "to_improve": ["Completar os 5 elementos da proposta: Agente + Ação + Meio/Modo + Finalidade + Detalhamento."],
            "examples_from_text": [sample_last] if sample_last else [],
            "recommendations": ["Na conclusão, estruture uma frase completa respondendo: Quem vai fazer? O quê? Como? Para quê?"],
        },
    ]

    strengths = []
    weaknesses = []
    for comp in competencies:
        if comp["score"] >= 160:
            strengths.append(f"{comp['id']}: bom desempenho ({comp['score']}/200)")
        elif comp["score"] <= 120:
            weaknesses.append(f"{comp['id']}: precisa de reforço ({comp['score']}/200)")

    if not strengths:
        strengths.append("Compreensão inicial do tema e estrutura em construção.")
    if not weaknesses:
        weaknesses.append("Pequenos ajustes de polimento para buscar a nota máxima.")

    effective_tone = "rigido" if (tone == "rigido" and age_verified_16 and email_verified) else "calmo"
    if effective_tone == "rigido":
        if total >= 760:
            tone_intro = f"Excelente trabalho! Nota estimada {total}/1000 ({level_label}). Você mostrou domínio e firmeza na redação."
        else:
            tone_intro = f"Atenção total! Nota estimada {total}/1000 ({level_label}). Esse desempenho ainda está abaixo do que você pode entregar — corrija já os {len(errors)} desvios apontados e pare de perder pontos fáceis!"
    else:
        tone_intro = f"Nota estimada pela IA: {total}/1000 (Nível {level_label})."

    summary_comment = (
        f"{tone_intro} "
        f"Seu texto possui {word_count} palavras e {para_count} parágrafo(s). "
        f"Foram identificados {len(errors)} ponto(s) de atenção na análise linguística. "
        f"Lembre-se: esta pontuação é uma estimativa educacional e não substitui a correção oficial do INEP."
    )

    return {
        "total": total,
        "tone_used": effective_tone,
        "is_ai_estimate": True,
        "performance_level": level_label,
        "word_count": word_count,
        "paragraph_count": para_count,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "competencies": competencies,
        "errors": errors,
        "comment": summary_comment,
    }


def improve_essay(text: str, theme: str = "", api_key: str = "") -> dict:
    """
    Gera uma versão revisada da redação mantendo o conteúdo do estudante,
    sem nunca substituir automaticamente o original.
    """
    if api_key:
        prompt = (
            f"Você é um professor experiente de redação do ENEM. Revise a redação abaixo sobre o tema '{theme}' "
            f"melhorando gramática, pontuação, coesão, introdução, desenvolvimento, conclusão e proposta de intervenção "
            f"(agente, ação, meio, finalidade e detalhamento), mantendo a ideia central do estudante.\n\n"
            f"Redação original:\n{text}"
        )
        ai_improved = call_gemini(prompt, api_key, tone="didatico")
        if ai_improved:
            return {
                "original": text,
                "improved": ai_improved.strip(),
                "notes": [
                    "Correção gramatical e de pontuação aplicada.",
                    "Coesão aprimorada com operadores argumentativos.",
                    "Proposta de intervenção estruturada com os elementos do ENEM.",
                ],
                "source": "Gemini AI",
            }

    # Revisão determinística em Python preservando o texto do aluno
    revised = text.strip()
    replacements = [
        (r"\bconcerteza\b", "com certeza"),
        (r"\bmenas\b", "menos"),
        (r"\bimpecilho\b", "empecilho"),
        (r"\bprevilégio\b", "privilégio"),
        (r"\bbeneficiente\b", "beneficente"),
        (r"\banalizar\b", "analisar"),
        (r"\bexessão\b", "exceção"),
        (r"\bhouveram\b", "houve"),
        (r"\bagente\s+(precisa|deve|vai|tem|faz|percebe)\b", r"a sociedade \1"),
        (r"\ba\s+gente\b", "a sociedade"),
        (r"\bà\s+(partir|fazer|ser|ter|estudar)\b", r"a \1"),
        (r"\ba\s+medida\s+que\b", "à medida que"),
        (r"\s+([,.;:!?])", r"\1"),
    ]
    for pat, rep in replacements:
        revised = re.sub(pat, rep, revised, flags=re.IGNORECASE)

    for conn in ["Portanto", "Além disso", "Entretanto", "Contudo", "Todavia", "Ademais", "Dessa forma", "Nesse sentido"]:
        revised = re.sub(rf"(^|[.!?]\s+)({re.escape(conn)})\s+(?![,])", r"\1\2, ", revised)

    revised = re.sub(
        r"\b(O governo|A sociedade|Os alunos|O Brasil|A população|As pessoas|O Estado),\s+(é|são|deve|devem|precisa|precisam|tem|têm|foi|foram|faz|fazem)\b",
        r"\1 \2",
        revised,
        flags=re.IGNORECASE,
    )
    revised = re.sub(r"([a-zà-ú0-9])\s+(mas|porém|contudo|todavia)\s+", r"\1, \2 ", revised, flags=re.IGNORECASE)

    lines = [l.strip() for l in revised.splitlines() if l.strip()]
    fixed_lines = []
    for l in lines:
        if len(l) >= 10 and not re.search(r"[.!?]$", l):
            l += "."
        fixed_lines.append(l)
    revised = "\n\n".join(fixed_lines)

    notes = [
        "Corrigidos desvios ortográficos, crase, concordância e espaços antes da pontuação.",
        "Ajustadas vírgulas após conectivos deslocados e antes de conjunções adversativas.",
    ]
    if not re.search(r"(por meio de|através de|mediante)", revised, re.IGNORECASE):
        revised += (
            "\n\n[Sugestão de complemento na conclusão]: Portanto, cabe ao Ministério da Educação, por meio de "
            "investimentos e campanhas educativas nas escolas, promover ações contínuas a fim de solucionar a problemática de forma efetiva."
        )
        notes.append("Adicionada sugestão de complemento para os 5 elementos da proposta de intervenção.")

    return {
        "original": text,
        "improved": revised,
        "notes": notes,
        "source": "Revisor Linguístico Local",
    }


def parse_exam_question_text(raw_text: str) -> dict:
    """
    Extrai estrutura de questão (enunciado e alternativas A, B, C, D, E)
    para etapa de conferência antes da correção.
    """
    text = raw_text.strip()
    opts = {}
    for letter in ("A", "B", "C", "D", "E"):
        m = re.search(rf"(?:^|\n|\s)\(?{letter}\)?[\)\.\-:]\s+([^\n]+)", text)
        if m:
            opts[letter] = m.group(1).strip()

    stem = text
    first_opt = re.search(r"(?:^|\n|\s)\(?A\)?[\)\.\-:]\s+", text)
    if first_opt:
        stem = text[:first_opt.start()].strip()

    return {
        "stem": stem or text,
        "options": opts,
        "has_alternatives": len(opts) >= 2,
    }


def extract_pdf_text(pdf_bytes: bytes, max_pages: int = 5) -> str:
    if PdfReader is None:
        return "Biblioteca pypdf não instalada. Rode: pip install pypdf"
    reader = PdfReader(io.BytesIO(pdf_bytes))
    chunks = []
    for i, page in enumerate(reader.pages[:max_pages], start=1):
        txt = (page.extract_text() or "").strip()
        if txt:
            chunks.append(f"[Página {i}]\n{txt}")
    return "\n\n".join(chunks) if chunks else "PDF sem texto selecionável (use uma chave Gemini para OCR de imagem)."


def search_wikipedia_pt(query: str) -> dict | None:
    try:
        clean = re.sub(r"(explica|o que é|quem foi|cai no enem|como funciona)", "", query, flags=re.IGNORECASE).strip() or query
        url = f"https://pt.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(clean)}&format=json&srlimit=1"
        req = urllib.request.Request(url, headers={"User-Agent": "ENEM-IA-PRO/2.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        hits = data.get("query", {}).get("search", [])
        if not hits:
            return None
        title = hits[0]["title"]
        sum_url = f"https://pt.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title)}"
        req2 = urllib.request.Request(sum_url, headers={"User-Agent": "ENEM-IA-PRO/2.0"})
        with urllib.request.urlopen(req2, timeout=8) as resp2:
            sum_data = json.loads(resp2.read().decode("utf-8"))
        return {"title": title, "extract": sum_data.get("extract", "")}
    except Exception:
        return None


def call_gemini(prompt: str, api_key: str, tone: str = "didatico", image_b64: str | None = None, mime_type: str | None = None) -> str | None:
    if not api_key:
        return None
    if tone == "rigido":
        persona = (
            "Você é um professor particular linha-dura e exigente do ENEM (modo Rígido +16). "
            "Quando o estudante acertar, elogie com entusiasmo; quando errar, dê uma bronca firme e direta cobrando atenção, "
            "sem palavrões pesados e sem inventar trechos ou fontes."
        )
    else:
        persona = (
            "Você é um professor particular calmo, acolhedor e experiente do ENEM. Seja respeitoso, didático, objetivo e claro. "
            "Nunca use palavrões, nunca humilhe o estudante e nunca invente trechos ou fontes."
        )
    parts = [{"text": f"{persona}\n\n{prompt}"}]
    if image_b64 and mime_type:
        parts.append({"inlineData": {"mimeType": mime_type, "data": image_b64}})
    payload = json.dumps({"contents": [{"parts": parts}]}).encode("utf-8")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={urllib.parse.quote(api_key)}"
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=22) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return None


# ==========================================
# SISTEMA DE VOZ PROFISSIONAL (PT-BR)
# ==========================================
VOICE_PRESETS = {
    "fem-francisca": ("pt-BR-FranciscaNeural", "+0Hz"),
    "fem-suave": ("pt-BR-FranciscaNeural", "-3Hz"),
    "neutra-edu": ("pt-BR-ThalitaMultilingualNeural", "+0Hz"),
    "masc-antonio": ("pt-BR-AntonioNeural", "+0Hz"),
    "masc-grave": ("pt-BR-AntonioNeural", "-6Hz"),
}

TTS_CACHE: dict[tuple[str, str, str], tuple[bytes, str]] = {}


def normalize_text_for_speech(text: str) -> str:
    t = re.sub(r'[*_`#>"()\[\]]', " ", text)
    t = re.sub(r"\bex\s*:", "exemplo:", t, flags=re.IGNORECASE)
    t = t.replace("Δ", "delta ").replace("√", "raiz de ")
    t = t.replace("²", " ao quadrado").replace("³", " ao cubo")
    t = t.replace("m/s", "metros por segundo").replace("kWh", "quilowatt hora")
    t = re.sub(r"\bC([1-5])\b", r"Competência \1", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


async def _generate_edge_tts_bytes(text: str, gender: str = "female", voice_name: str = "") -> bytes | None:
    if edge_tts is None:
        return None
    if voice_name in VOICE_PRESETS:
        voice, pitch = VOICE_PRESETS[voice_name]
    else:
        voice = "pt-BR-FranciscaNeural" if gender == "female" else ("pt-BR-ThalitaMultilingualNeural" if gender == "neutral" else "pt-BR-AntonioNeural")
        pitch = "+0Hz"
    clean = normalize_text_for_speech(text)
    if not clean:
        return None
    communicate = edge_tts.Communicate(clean, voice, pitch=pitch)
    out = io.BytesIO()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            out.write(chunk["data"])
    return out.getvalue()


def synthesize_elevenlabs_mp3(text: str, eleven_key: str, gender: str = "female") -> bytes | None:
    if not eleven_key or not text.strip():
        return None
    voice_id = "21m00Tcm4TlvDq8ikWAM" if gender != "male" else "pNInz6obpgDQGcFmaJgB"
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/stream"
    payload = json.dumps({
        "text": normalize_text_for_speech(text),
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.8},
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"xi-api-key": eleven_key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read()
    except Exception as exc:
        print(f"[ELEVENLABS ERROR] {exc}")
        return None


def synthesize_openai_mp3(text: str, openai_key: str, gender: str = "female") -> bytes | None:
    if not openai_key or not text.strip():
        return None
    voice = "nova" if gender == "female" else ("alloy" if gender == "neutral" else "onyx")
    url = "https://api.openai.com/v1/audio/speech"
    payload = json.dumps({
        "model": "gpt-4o-mini-tts",
        "input": normalize_text_for_speech(text),
        "voice": voice,
        "response_format": "mp3",
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Authorization": f"Bearer {openai_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read()
    except Exception as exc:
        print(f"[OPENAI TTS ERROR] {exc}")
        return None


def synthesize_tts_mp3(
    text: str,
    gender: str = "female",
    voice_name: str = "",
    eleven_key: str = "",
    openai_key: str = "",
) -> tuple[bytes | None, str, int]:
    """
    Retorna (mp3_bytes, provider_used, latency_ms).
    """
    t0 = time.perf_counter()
    clean = normalize_text_for_speech(text)
    if not clean:
        return None, "none", 0

    cache_key = (clean, gender, voice_name)
    if cache_key in TTS_CACHE and not eleven_key and not openai_key:
        mp3, prov = TTS_CACHE[cache_key]
        return mp3, f"{prov}-cache", int((time.perf_counter() - t0) * 1000)

    if eleven_key:
        mp3 = synthesize_elevenlabs_mp3(clean, eleven_key, gender)
        if mp3:
            return mp3, "elevenlabs", int((time.perf_counter() - t0) * 1000)

    if openai_key:
        mp3 = synthesize_openai_mp3(clean, openai_key, gender)
        if mp3:
            return mp3, "openai-tts", int((time.perf_counter() - t0) * 1000)

    if edge_tts is not None:
        loop = asyncio.new_event_loop()
        try:
            asyncio.set_event_loop(loop)
            mp3 = loop.run_until_complete(_generate_edge_tts_bytes(clean, gender, voice_name))
            if mp3:
                if len(TTS_CACHE) < 150:
                    TTS_CACHE[cache_key] = (mp3, "edge-neural")
                return mp3, "edge-neural", int((time.perf_counter() - t0) * 1000)
        except Exception as exc:
            print(f"[EDGE-TTS ERROR] {exc}")
        finally:
            try:
                loop.close()
            except Exception:
                pass

    if gTTS is not None and gender in ("female", "neutral"):
        try:
            buf = io.BytesIO()
            tts = gTTS(text=clean, lang="pt", tld="com.br", slow=False)
            tts.write_to_fp(buf)
            return buf.getvalue(), "gtts", int((time.perf_counter() - t0) * 1000)
        except Exception as exc:
            print(f"[GTTS ERROR] {exc}")

    return None, "unavailable", int((time.perf_counter() - t0) * 1000)
