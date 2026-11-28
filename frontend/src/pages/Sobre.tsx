import { SITE } from '../lib/site'
import { TetosDeUso } from '../components/TetosDeUso'
import { CorrecoesNoChangelog } from '../components/ui/CorrecoesNoChangelog'
import { DESCRICAO_SELO, ROTULO_SELO, type Selo } from '../components/entidade/proveniencia'

/** Ordem de exibição dos selos, do mais firme ao menos firme. Os textos vêm de `proveniencia.ts` (fonte única, a mesma dos KPIs e do relatório). */
const SELOS: Selo[] = ['fato', 'estimado', 'inferido']

/** Instituições de onde o projeto coleta dados (lista editorial, conferida contra `catalog/sources/`): as do ecossistema da Internet primeiro, depois reguladores e governo, depois as demais. */
const INSTITUICOES: { grupo: string; itens: { nome: string; o_que: string; nota?: string }[] }[] = [
  {
    grupo: 'Ecossistema da Internet',
    itens: [
      { nome: 'NIC.br', o_que: 'Registro.br: origens de prefixos, listas de numeração e contatos de ASNs (RDAP); IX.br: looking glasses, route servers e cadastro de membros; Cetic.br: TIC Domicílios e TIC Provedores' },
      { nome: 'LACNIC', o_que: 'delegações de ASNs e de IPv4 ao Brasil, histórico, transferências e infraestrutura crítica' },
      { nome: 'APNIC', o_que: 'APNIC Labs: estimativas de usuários por AS e validação de RPKI e de DNSSEC por AS' },
      { nome: 'RIPE NCC', o_que: 'RIPE RIS: tabelas BGP globais; nomes de ASNs' },
      { nome: 'RouteViews (Universidade de Oregon)', o_que: 'tabelas e updates BGP' },
      { nome: 'PeeringDB', o_que: 'redes, IXPs, instalações e contatos de redes brasileiras' },
      { nome: 'CAIDA', o_que: 'AS Rank, relações entre ASNs, organização por ASN e testes de endereço de origem (Spoofer)' },
      { nome: 'DE-CIX', o_que: 'route servers do Rio de Janeiro e de São Paulo' },
      { nome: 'MANRS', o_que: 'participantes do programa de operadores, só agregados' },
      { nome: 'IANA e Team Cymru', o_que: 'bogons' },
      { nome: 'RADB (Merit) e TC IRR', o_que: 'objetos route e route6 dos ASNs brasileiros' },
      { nome: 'NLnet Labs', o_que: 'Routinator, validação RPKI (ROAs e ASPA)' },
    ],
  },
  {
    grupo: 'Reguladores e governo',
    itens: [
      { nome: 'Anatel', o_que: 'outorgas (SCM, SMP, STFC, SeAC), acessos (SICI), estações, qualidade, reclamações, multas, satélites, FUST e atribuição de faixas' },
      { nome: 'Governo federal', o_que: 'Receita Federal: cadastro e quadro societário do CNPJ; CGU: sanções (CEIS e CNEP); Compras.gov.br (PNCP): contratos; BNDES: financiamentos; Consumidor.gov.br: reclamações' },
      { nome: 'IBGE', o_que: 'malhas municipal e rodoviária, Censo e PNAD' },
      { nome: 'ANEEL', o_que: 'linhas de transmissão de alta tensão (SIGEL)' },
    ],
  },
  {
    grupo: 'Demais instituições',
    itens: [
      { nome: 'Cloudflare Radar', o_que: 'IPv6, tráfego, velocidade, BGP e quedas', nota: 'CC BY-NC 4.0' },
      { nome: 'OONI', o_que: 'medições de interferência na rede, agregadas por AS', nota: 'CC BY-NC-SA 4.0' },
      { nome: 'Shodan', o_que: 'contagens de serviços expostos por ASN' },
      { nome: 'abuse.ch', o_que: 'Feodo Tracker: servidores de botnets, só contagens por ASN' },
      { nome: 'DB-IP', o_que: 'geolocalização de prefixos' },
      { nome: 'OpenStreetMap (Nominatim)', o_que: 'geocodificação de endereços de outorgas e de organizações internacionais' },
      { nome: 'BrasilAPI', o_que: 'cadastro de CNPJ' },
      { nome: 'TeleGeography', o_que: 'cabos submarinos', nota: 'CC BY-SA 4.0' },
      { nome: 'ITU', o_que: 'enlaces terrestres de transmissão (BBmaps)' },
    ],
  },
]

/** Seções do Sobre: fonte única dos títulos, dos `id` de âncora e do índice no topo. */
export const SECOES_SOBRE = [
  { id: 'software', titulo: `O software: ${SITE.software}` },
  { id: 'como-funciona', titulo: 'Como funciona' },
  { id: 'selos', titulo: 'Como ler os selos: fato, estimado e inferido' },
  { id: 'contagens', titulo: 'Por que há vários totais' },
  { id: 'acesso', titulo: 'Acesso sem login, limites e como citar' },
  { id: 'fontes', titulo: 'Fontes de dados' },
  { id: 'mapas', titulo: 'Por que os mapas estão com o sul para cima?' },
  { id: 'tecnologia', titulo: 'Tecnologia' },
  { id: 'contato', titulo: 'Contato' },
] as const

const tituloDe = (id: (typeof SECOES_SOBRE)[number]['id']) => SECOES_SOBRE.find((x) => x.id === id)!.titulo

export function Sobre() {
  return (
    <div className="max-w-3xl space-y-8">
      <div>
        <h1 className="text-titulo-1 text-gray-900">{SITE.nome}</h1>
        <p className="text-gray-500 text-sm mt-1">{SITE.nomeExtenso}</p>
      </div>

      <section className="rounded-lg border border-gray-200 bg-gray-50 px-5 py-4" data-testid="sobre-aviso-ia">
        <p className="text-sm text-gray-700 leading-relaxed">
          O projeto foi desenvolvido com uso intensivo de IA generativa (Claude, da Anthropic), no código e nos textos. A revisão
          humana é da metodologia, não de cada resultado exibido.
        </p>
      </section>

      <nav aria-label="Nesta página" data-testid="sobre-indice">
        <h2 className="text-sm font-semibold text-gray-700">Nesta página</h2>
        <ul className="mt-1 columns-1 sm:columns-2 gap-6 text-sm">
          {SECOES_SOBRE.map((x) => (
            <li key={x.id}><a href={`#${x.id}`} className="text-primario-600 hover:underline">{x.titulo}</a></li>
          ))}
        </ul>
      </nav>

      <section className="space-y-4">
        <p className="text-sm text-gray-600 leading-relaxed">
          O <strong className="text-gray-800">{SITE.nome}</strong> organiza informações públicas sobre rotas, PTTs, ASes,
          operadoras e o território, oferecendo uma visão mais clara da infraestrutura lógica da Internet no país. Mais
          do que listar dados técnicos, ele os transforma em conhecimento útil para quem opera,
          pesquisa, planeja ou quer entender como a Internet brasileira se conecta. Todo número tem
          fonte e data, e o que é inferido ou estimado vem rotulado como tal.
        </p>
        <p className="text-sm text-gray-600 leading-relaxed">
          O site é mantido pela <strong className="text-gray-800">{SITE.mantenedor}</strong>, sem fins lucrativos, e é
          gratuito.
        </p>
      </section>

      <section id="software" className="scroll-mt-28 space-y-4">
        <h2 className="text-base font-semibold text-gray-800">{tituloDe('software')}</h2>
        <p className="text-sm text-gray-600 leading-relaxed">
          O {SITE.nome} roda sobre o <strong className="text-gray-800">{SITE.software}</strong>, software livre sob a
          licença GNU Affero General Public License, versão 3 ou posterior (AGPL-3.0-or-later). O código-fonte que esta
          instância roda está em{' '}
          <a href={SITE.codigoFonte} target="_blank" rel="noopener noreferrer" className="text-primario-600 hover:underline break-all">
            {SITE.codigoFonte.replace(/^https?:\/\//, '')}
          </a>
          {' '}(versão {__APP_VERSION__}).
        </p>
        <p className="text-sm text-gray-600 leading-relaxed">
          Em Guarani, <strong className="text-gray-800">Arandu</strong> pode ser entendido como
          sabedoria, conhecimento, entendimento. Ainda em Guarani, <strong className="text-gray-800">Tape</strong>{' '}
          ou <strong className="text-gray-800">Rape</strong> é
          caminho. Juntas, as palavras formam a ideia de caminho do conhecimento.
        </p>
        <p className="text-sm text-gray-600 leading-relaxed">
          A pronúncia é aproximadamente <strong className="text-gray-800">a-ran-du-ra-PÉ</strong>,
          com acento na última sílaba. Os sons de <em>r</em> em <em>ran</em> e <em>ra</em> são
          suaves, como em "arara" ou "arado", não o <em>r</em> forte de "rua". O final <em>pe</em>{' '}
          soa como "pé".
        </p>
        <p className="text-sm text-gray-600 leading-relaxed">
          O nome foi escolhido porque a Internet também é feita de caminhos. Cada rota anunciada,
          cada Sistema Autônomo, cada ponto de troca de tráfego e cada interconexão ajudam a compor
          a malha invisível que sustenta a comunicação no Brasil. Mas esses caminhos só fazem
          sentido quando podem ser observados, compreendidos e analisados.
        </p>
        <p className="text-sm text-gray-600 leading-relaxed">
          O nome carrega também uma escolha simbólica: poucas marcas são tão brasileiras quanto a presença dos idiomas dos
          povos originários no nosso vocabulário de todo dia. Palavras como abacaxi, mandioca, capivara, tatu, pipoca,
          guaraná e jabuticaba, ou nomes de lugares como Ipanema, Guanabara, Niterói e Aracaju,
          vêm em boa parte do tupi-guarani e atravessam o português falado no país. Batizar o
          projeto com uma expressão dessa origem é uma forma de reconhecer e honrar essa herança, e
          de afirmar, já no nome, que aqui o foco são as redes e a infraestrutura da Internet no
          Brasil.
        </p>
      </section>

      <section id="como-funciona" className="scroll-mt-28 space-y-3">
        <h2 className="text-base font-semibold text-gray-800">{tituloDe('como-funciona')}</h2>
        <p className="text-sm text-gray-600 leading-relaxed">
          Os dados de fontes públicas são processados em um pipeline offline e publicados
          semanalmente; cada fonte é coletada no seu próprio calendário. Cada publicação gera um
          {' '}<em>snapshot</em> datado. <CorrecoesNoChangelog /> Os dois snapshots mais recentes abrem sem login; os anteriores continuam guardados e abrem com login. Todos os resultados são
          pré-computados, e a interface nunca aguarda processamento em tempo real.
        </p>
        <p className="text-sm text-gray-600 leading-relaxed">
          O pipeline coleta tabelas BGP dos looking glasses Telnet dos PTTs do IX.br, baixa
          dumps MRT de múltiplos coletores RouteViews e RIPE RIS para obter uma visão da tabela
          de roteamento global, e cruza essas informações com dados cadastrais do Registro.br,
          LACNIC, PeeringDB e RIPE NCC. Também incorpora outorgas de Serviço de Comunicação
          Multimídia (SCM), Serviço Móvel Pessoal (SMP), Serviço Telefônico Fixo Comutado (STFC)
          e Serviço de Acesso Condicionado (SeAC, TV por assinatura) publicadas pela Anatel,
          cruzando prestadoras licenciadas com os ASes brasileiros identificados.
        </p>
        <p className="text-sm text-gray-600 leading-relaxed">
          Além das outorgas, o pipeline ingere os <strong className="text-gray-800">acessos
          declarados ao SICI</strong>, a declaração mensal obrigatória de toda prestadora à
          Anatel, tanto de banda larga fixa quanto de telefonia móvel: quantos acessos em
          serviço cada CNPJ tem, por município, tecnologia e faixa de velocidade (fixa) ou
          modalidade de cobrança e geração de rede (móvel). Esses números são cruzados com as
          outorgas SCM/SMP e com os ASes identificados, alimentando as páginas de operadora,
          município e a seção de estatísticas de telefonia. Por fim, quatro camadas de
          infraestrutura física completam o mapa: enlaces terrestres de fibra e micro-ondas do{' '}
          <strong className="text-gray-800">ITU BBmaps</strong>, o traçado dos{' '}
          <strong className="text-gray-800">cabos submarinos</strong> e pontos de aterrissagem
          do TeleGeography Submarine Cable Map, as{' '}
          <strong className="text-gray-800">linhas de transmissão de alta tensão</strong> do
          SIGEL/ANEEL e a <strong className="text-gray-800">malha rodoviária nacional</strong> do
          IBGE (BC250). Essas camadas são relevantes porque faixas de domínio de rodovias e linhas de transmissão
          frequentemente carregam cabos OPGW/fibra usados também para telecom, embora nem o SIGEL
          nem o IBGE informem quais trechos especificamente têm essa fibra.
        </p>
        <p className="text-sm text-gray-600 leading-relaxed">
          Além do estado estático da tabela de roteamento, o pipeline analisa a{' '}
          <strong className="text-gray-800">estabilidade BGP</strong> dos ASes brasileiros ao
          longo do tempo. Para cada snapshot, são baixados e processados os arquivos de{' '}
          <em>updates</em> MRT do coletor <code className="font-mono bg-gray-100 px-0.5 rounded text-xs">route-views.saopaulo</code>{' '}
          referentes aos <strong className="text-gray-800">7 dias anteriores</strong> à coleta.
          Esses arquivos registram cada anúncio e retirada de rota ao longo do período, permitindo
          calcular métricas de instabilidade por AS e por prefixo: total de eventos, flaps,
          pico de atividade por hora e sequências repetidas de announce/withdraw. Em uma segunda
          etapa, os ASes mais ruidosos são analisados em detalhe, relendo os arquivos MRT com o
          AS_PATH completo dos eventos, para identificar se o ruído tem origem no próprio AS,
          em um prefixo específico, ou em um upstream instável.
        </p>
      </section>

      <section id="selos" className="space-y-3 scroll-mt-28" data-testid="sobre-selos">
        <h2 className="text-base font-semibold text-gray-800">{tituloDe('selos')}</h2>
        <p className="text-sm text-gray-600 leading-relaxed">
          Os indicadores trazem, por extenso, a natureza do dado, a fonte e a data de referência (por exemplo, &ldquo;Estimado · APNIC Labs · ref. 2026-11-15&rdquo;).
          O selo diz o quanto o número pode ser tomado como observação direta.
        </p>
        <dl className="space-y-2 text-sm text-gray-700">
          {SELOS.map((k) => (
            <div key={k}><dt className="inline font-semibold">{ROTULO_SELO[k]}:</dt> <dd className="inline" data-selo-def={k}>{DESCRICAO_SELO[k]}</dd></div>
          ))}
        </dl>
      </section>

      <section id="contagens" className="space-y-3 scroll-mt-28" data-testid="sobre-contagens">
        <h2 className="text-base font-semibold text-gray-800">{tituloDe('contagens')}</h2>
        <p className="text-sm text-gray-600 leading-relaxed">
          O mesmo nome (&ldquo;ASNs brasileiros&rdquo;, &ldquo;participantes&rdquo;, &ldquo;declarantes&rdquo;, &ldquo;municípios&rdquo;, &ldquo;usuários&rdquo;) pode contar
          conjuntos diferentes. Um total depende de três escolhas: a regra de &ldquo;brasileiro&rdquo; (os ASNs brasileiros são os da delegação do LACNIC ao Brasil, alocada
          pelo Registro.br; a lista de origens do Registro.br inclui também ASes estrangeiros autorizados a originar prefixos brasileiros e por isso tem mais ASNs); o que conta como presença (sessão com o route server, cadastro de participantes ou prefixo visto no PTT); e se o número
          é uma união ou uma soma por PTT, com qual denominador. Por isso cada rótulo do site diz o universo, e dois números do mesmo nome com valores diferentes na mesma
          página seriam um defeito. A soma dos usuários estimados por PTT, por exemplo, conta o mesmo usuário em cada PTT onde o seu ASN aparece e não é o total do país.
        </p>
      </section>

      <section id="acesso" className="space-y-3 scroll-mt-28">
        <h2 className="text-base font-semibold text-gray-800">{tituloDe('acesso')}</h2>
        <p className="text-sm text-gray-600 leading-relaxed">
          Sem login ficam abertas as páginas de entrada, os dois snapshots mais recentes e a primeira página (até 100 linhas, pela ordem escolhida) das listas, como prévia.
          Páginas avançadas funcionam enquanto durar um orçamento de uso; os snapshots anteriores, as listas completas, o histórico e os contatos exigem login (conta gratuita).
        </p>
        <p className="text-sm text-gray-600 leading-relaxed" data-testid="sobre-citacao">
          O botão &ldquo;Citar este dado&rdquo; gera um texto com os valores mostrados, a data do snapshot e as fontes com as datas de referência, além do endereço permanente.
          Esse endereço fixa o snapshot e <strong>abre sem login enquanto o snapshot estiver entre os dois mais recentes</strong>, em geral cerca de duas semanas, pois os
          snapshots são semanais. Depois disso o endereço exige login; a citação continua valendo por trazer os valores e as fontes.
        </p>
        <TetosDeUso />
      </section>

      <section id="fontes" className="scroll-mt-28 space-y-4" data-testid="sobre-fontes">
        <h2 className="text-base font-semibold text-gray-800">{tituloDe('fontes')}</h2>
        <p className="text-sm text-gray-600">
          Todos os dados utilizados são públicos e de livre acesso. Nenhuma informação privada
          ou proprietária é coletada ou exibida. Estas são as instituições de onde o {SITE.software} coleta dados; cada fonte, com
          endereço, licença e cadência de coleta, está em <a href="/fontes" className="text-primario-600 hover:underline">Fontes e licenças</a>.
        </p>

        {INSTITUICOES.map((g) => (
          <div key={g.grupo} className="space-y-1">
            <h3 className="text-sm font-semibold text-gray-700">{g.grupo}</h3>
            <ul className="list-disc pl-5 space-y-1 text-sm text-gray-700">
              {g.itens.map((i) => (
                <li key={i.nome}>
                  <span className="font-medium text-gray-800">{i.nome}</span> ({i.o_que}){i.nota ? <span className="text-xs text-gray-500">. {i.nota}</span> : null}
                </li>
              ))}
            </ul>
          </div>
        ))}

        <p className="text-xs text-gray-500">
          Geolocalização por IP:{' '}
          <a href="https://db-ip.com" target="_blank" rel="noopener noreferrer" className="text-primario-600 hover:underline">IP Geolocation by DB-IP</a>
          {' '}(DB-IP City Lite, Creative Commons Atribuição 4.0, com dados do GeoNames); o {SITE.nome} não serve a posição de cada prefixo ou IP, só agregados por ASN e município.
          Geocodificação: &copy; colaboradores do OpenStreetMap, ODbL 1.0 (Nominatim). MANRS: provided by the MANRS with support from the Global Cyber Alliance; os termos
          permitem divulgar dados de outras redes só de forma agregada, e o {SITE.nome} nunca lista organizações nem marca ASNs (recortes com menos de 5 participantes ficam ocultos);
          o MANRS e a GCA não endossam este uso.
        </p>
      </section>

      <section id="mapas" className="scroll-mt-28 space-y-3">
        <h2 className="text-base font-semibold text-gray-800">{tituloDe('mapas')}</h2>
        <p className="text-sm text-gray-600 leading-relaxed">
          Os mapas não estão de ponta-cabeça, porque não existe orientação "certa". O norte para
          cima é uma convenção sem base física: a Terra não tem topo. A orientação virou padrão a
          partir dos mapas europeus dos séculos 15 e 16, e o hábito se consolidou por repetição,
          sem necessidade técnica. Em maio de 2025 o IBGE publicou um{' '}
          <a href="https://agenciabrasil.ebc.com.br/geral/noticia/2025-05/ibge-lanca-mapa-mundi-invertido-com-sul-no-topo"
            target="_blank" rel="noopener noreferrer" className="text-primario-600 hover:underline">
            mapa-múndi oficial com o sul no topo
          </a>, justamente para tornar essa convenção visível. O {SITE.nome} segue a mesma lógica
          por padrão; um clique no ícone de bússola, no canto do mapa, alterna entre sul e norte
          para cima.
        </p>
      </section>

      <section id="tecnologia" className="scroll-mt-28 space-y-3">
        <h2 className="text-base font-semibold text-gray-800">{tituloDe('tecnologia')}</h2>
        <p className="text-sm text-gray-600 leading-relaxed">
          O backend é escrito em <strong className="text-gray-700">Python</strong>, com um
          pipeline de coleta e processamento modular e uma API REST construída com{' '}
          <strong className="text-gray-700">FastAPI</strong>. Os dados são armazenados como
          arquivos JSON comprimidos, sem banco de dados relacional, o que simplifica o
          deployment e facilita a replicação do pipeline.
        </p>
        <p className="text-sm text-gray-600 leading-relaxed">
          O frontend é uma SPA em <strong className="text-gray-700">React</strong> com{' '}
          <strong className="text-gray-700">TypeScript</strong> e{' '}
          <strong className="text-gray-700">Tailwind CSS</strong>. As visualizações de grafos
          usam <strong className="text-gray-700">D3.js</strong>, os mapas Hilbert do espaço de
          endereçamento são renderizados em <strong className="text-gray-700">Canvas</strong>, e
          os mapas geográficos usam <strong className="text-gray-700">MapLibre GL</strong>. Toda a
          infraestrutura roda em contêineres <strong className="text-gray-700">Docker</strong>{' '}
          com <strong className="text-gray-700">nginx</strong> como proxy reverso.
        </p>
        <p className="text-sm text-gray-600 leading-relaxed">
          O projeto foi desenvolvido com uso intensivo de IA generativa:
          o assistente <strong className="text-gray-700">Claude</strong> (Anthropic) foi
          utilizado em praticamente todas as etapas: escrita de código, modelagem de dados,
          depuração, documentação e revisão de lógica. Isso acelerou significativamente o
          desenvolvimento, mas também significa que o código deve ser lido com atenção crítica.
        </p>
      </section>

      <section id="contato" className="space-y-3 scroll-mt-28">
        <h2 className="text-base font-semibold text-gray-800">{tituloDe('contato')}</h2>
        <p className="text-sm text-gray-600">
          Correções de dados, dúvidas e problemas de acessibilidade:{' '}
          <a href={`mailto:${SITE.contato}`} className="text-primario-600 hover:underline">{SITE.contato}</a>.
        </p>
      </section>

    </div>
  )
}
