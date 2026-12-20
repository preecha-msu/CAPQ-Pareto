\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{Definitions/mdpi_fi}[2026/12/15 MDPI Official-Compatible LaTeX Class (ACS Style)]
\DeclareOption*{\relax}
\ProcessOptions\relax
\LoadClass[10pt,a4paper]{article}
\RequirePackage[T1]{fontenc}
\RequirePackage[utf8]{inputenc}
\RequirePackage{lmodern}
\IfFileExists{microtype.sty}{\RequirePackage{microtype}}{}
\RequirePackage[a4paper,left=3.2cm,right=1.8cm,top=2.2cm,bottom=2.3cm,headheight=15pt]{geometry}
\RequirePackage{fancyhdr}
\RequirePackage{lastpage}
\RequirePackage{lineno}
\RequirePackage{titlesec}
\RequirePackage{enumitem}
\RequirePackage{changepage}
\RequirePackage{float}
\RequirePackage{caption}
\RequirePackage{array}

\captionsetup{font={small},labelfont={bf},labelsep=period,justification=justified,singlelinecheck=false}
\setlength{\parindent}{0.55cm}
\setlength{\parskip}{2pt}
\linespread{1.08}
\setlength{\emergencystretch}{3em}
\IfFileExists{xurl.sty}{\RequirePackage{xurl}}{\RequirePackage[hyphens]{url}}
\sloppy
\IfFileExists{placeins.sty}{\RequirePackage[section]{placeins}}{\providecommand{\FloatBarrier}{}}

% Official MDPI Top-Aligned Float Pages & Harmonized Heading/Figure/Table Spacing
\makeatletter
\setlength{\@fptop}{0pt}
\setlength{\@fpsep}{14pt}
\setlength{\@fpbot}{0pt plus 1fil}
\makeatother
\renewcommand{\topfraction}{0.90}
\renewcommand{\bottomfraction}{0.80}
\renewcommand{\textfraction}{0.08}
\renewcommand{\floatpagefraction}{0.80}
\setcounter{topnumber}{4}
\setcounter{bottomnumber}{3}
\setcounter{totalnumber}{6}
\setlength{\textfloatsep}{13pt plus 2pt minus 2pt}
\setlength{\floatsep}{12pt plus 2pt minus 2pt}
\setlength{\intextsep}{12pt plus 2pt minus 2pt}
\captionsetup[table]{font={small},labelfont={bf},labelsep=period,justification=justified,singlelinecheck=false,position=top,aboveskip=0pt,belowskip=5pt}
\captionsetup[figure]{font={small},labelfont={bf},labelsep=period,justification=justified,singlelinecheck=false,position=bottom,aboveskip=6pt,belowskip=0pt}

\newlength{\extralength}
\setlength{\extralength}{1.4cm}

\pagestyle{fancy}
\fancyhf{}
\fancyhead[L]{\footnotesize \textit{Future Internet} (Manuscript Submission --- Package \texttt{CAPQ-Pareto-FutureInternet-V5})}
\fancyhead[R]{\footnotesize \thepage\ of \pageref*{LastPage}}
\fancyfoot[L]{\footnotesize Pre-submission Build Anchored to Frozen Measurement Commit \texttt{b21ec9cb5b}}
\fancyfoot[R]{\footnotesize \textbf{MDPI ACS Citation Format}}
\renewcommand{\headrulewidth}{0.4pt}
\renewcommand{\footrulewidth}{0.4pt}

\titleformat{\section}{\large\bfseries}{\thesection.}{0.5em}{}
\titleformat{\subsection}{\normalsize\bfseries\itshape}{\thesubsection.}{0.5em}{}
\titleformat{\subsubsection}{\normalsize\itshape}{\thesubsubsection.}{0.5em}{}
\titlespacing*{\section}{0pt}{14pt plus 2pt minus 2pt}{5pt}
\titlespacing*{\subsection}{0pt}{10pt plus 2pt minus 1pt}{4pt}
\titlespacing*{\subsubsection}{0pt}{8pt plus 1pt minus 1pt}{3pt}

\newenvironment{mdpiwidetable}{\begin{adjustwidth}{-\extralength}{0cm}}{\end{adjustwidth}}
\newenvironment{mdpiwidefig}{\begin{adjustwidth}{-\extralength}{0cm}}{\end{adjustwidth}}
\newcolumntype{L}[1]{>{\raggedright\arraybackslash\sloppy\hspace{0pt}}p{#1}}
\newcolumntype{C}[1]{>{\centering\arraybackslash\sloppy\hspace{0pt}}p{#1}}
\newcolumntype{R}[1]{>{\raggedleft\arraybackslash\sloppy\hspace{0pt}}p{#1}}
\newcommand{\capqhdr}[2]{\begin{tabular}[t]{@{}#1@{}}#2\end{tabular}}
\newsavebox{\capqtabbox}
\newcommand{\capqfitbox}[1]{\sbox{\capqtabbox}{#1}\ifdim\wd\capqtabbox>\linewidth\resizebox{\linewidth}{!}{\usebox{\capqtabbox}}\else\usebox{\capqtabbox}\fi}

\gdef\@fiTitle{}
\gdef\@fiAuthor{}
\gdef\@fiAuthorNames{}
\gdef\@fiAffil{}
\gdef\@fiCorresp{}
\gdef\@fiAbstract{}
\gdef\@fiKeywords{}

\newcommand{\Title}[1]{\gdef\@fiTitle{#1}}
\newcommand{\TitleCitation}[1]{\gdef\@fiTitleCit{#1}}
\newcommand{\Author}[1]{\gdef\@fiAuthor{#1}}
\newcommand{\AuthorNames}[1]{\gdef\@fiAuthorNames{#1}}
\newcommand{\AuthorCitation}[1]{\gdef\@fiAuthorCit{#1}}
\newcommand{\orcidauthorA}{0009-0000-5964-4896}
\newcommand{\orcidA}{\,(\href{https://orcid.org/\orcidauthorA}{ORCID: \orcidauthorA})}
\newcommand{\address}[2][]{\gdef\@fiAffil{#2}}
\newcommand{\corres}[1]{\gdef\@fiCorresp{#1}}
\renewcommand{\abstract}[1]{\gdef\@fiAbstract{#1}}
\newcommand{\keyword}[1]{\gdef\@fiKeywords{#1}}

\newcommand{\fiTitle}[1]{\Title{#1}}
\newcommand{\fiAuthor}[1]{\Author{#1}}
\newcommand{\fiAffil}[1]{\address{#1}}
\newcommand{\fiCorresp}[1]{\corres{#1}}
\newcommand{\fiAbstract}[1]{\abstract{#1}}
\newcommand{\fiKeywords}[1]{\keyword{#1}}

\newcommand{\makemdpipaperheader}{%
  \thispagestyle{fancy}%
  \noindent{\small\textit{Article}}\\[4pt]
  {\LARGE\bfseries\raggedright \@fiTitle \par}\vspace{8pt}
  {\normalsize\bfseries \@fiAuthor \par}\vspace{5pt}
  {\footnotesize \@fiAffil \par}\vspace{3pt}
  {\footnotesize \@fiCorresp \par}\vspace{8pt}
  \noindent\rule{\textwidth}{0.5pt}\vspace{4pt}
  \noindent{\small\textbf{Abstract:} \@fiAbstract \par}\vspace{5pt}
  \noindent{\small\textbf{Keywords:} \@fiKeywords \par}\vspace{4pt}
  \noindent\rule{\textwidth}{0.5pt}\vspace{8pt}
  \linenumbers
}
\let\makefipaperheader\makemdpipaperheader

\newcommand{\mdpiBackItem}[2]{\vspace{4pt}\noindent\textbf{#1:} {\small #2}\par}
\newcommand{\supplementary}[1]{\mdpiBackItem{Supplementary Materials}{#1}}
\newcommand{\authorcontributions}[1]{\mdpiBackItem{Author Contributions}{#1}}
\newcommand{\funding}[1]{\mdpiBackItem{Funding}{#1}}
\newcommand{\institutionalreview}[1]{\mdpiBackItem{Institutional Review Board Statement}{#1}}
\newcommand{\informedconsent}[1]{\mdpiBackItem{Informed Consent Statement}{#1}}
\newcommand{\dataavailability}[1]{\mdpiBackItem{Data Availability Statement}{#1}}
\newcommand{\acknowledgments}[1]{\mdpiBackItem{Acknowledgments}{#1}}
\newcommand{\conflictsofinterest}[1]{\mdpiBackItem{Conflicts of Interest}{#1}}
\newcommand{\reftitle}[1]{}

\AtBeginDocument{%
  \setlength{\emergencystretch}{2.5em}%
  \ifdefined\pdfstringdefDisableCommands
    \pdfstringdefDisableCommands{%
      \def\allowbreak{}%
      \def\texttt#1{#1}%
      \def\textbf#1{#1}%
      \def\textit#1{#1}%
      \def\emph#1{#1}%
      \def\mathrm#1{#1}%
      \def\mathsf#1{#1}%
      \def~{ }%
    }%
  \fi
}
\endinput
