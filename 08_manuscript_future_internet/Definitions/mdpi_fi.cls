\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{Definitions/mdpi_fi}[2026/12/19 MDPI Future Internet Submit v1]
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
\captionsetup{font={small},labelfont={bf},labelsep=period,justification=justified,singlelinecheck=false}
\setlength{\parindent}{0.55cm}
\setlength{\parskip}{2pt}
\linespread{1.08}
\setlength{\emergencystretch}{3em}
\IfFileExists{xurl.sty}{\RequirePackage{xurl}}{\RequirePackage[hyphens]{url}}
\sloppy
\pagestyle{fancy}
\fancyhf{}
\fancyhead[L]{\footnotesize \textit{Future Internet} (Manuscript Submission --- Package \texttt{CAPQ-Pareto-FutureInternet-V4})}
\fancyhead[R]{\footnotesize \thepage\ of \pageref*{LastPage}}
\fancyfoot[L]{\footnotesize Pre-submission Build Anchored to Frozen Measurement Commit \texttt{b21ec9cb5b}}
\fancyfoot[R]{\footnotesize \textbf{MDPI Submission Format}}
\renewcommand{\headrulewidth}{0.4pt}
\renewcommand{\footrulewidth}{0.4pt}
\titleformat{\section}{\large\bfseries}{\thesection.}{0.5em}{}
\titleformat{\subsection}{\normalsize\bfseries\itshape}{\thesubsection.}{0.5em}{}
\titleformat{\subsubsection}{\normalsize\itshape}{\thesubsubsection.}{0.5em}{}
\titlespacing*{\section}{0pt}{11pt plus 2pt minus 2pt}{4pt}
\titlespacing*{\subsection}{0pt}{8pt plus 2pt minus 1pt}{3pt}
\newenvironment{mdpiwidetable}{\begin{adjustwidth}{-1.4cm}{0cm}}{\end{adjustwidth}}
\RequirePackage{array}
\newcolumntype{L}[1]{>{\raggedright\arraybackslash\sloppy\hspace{0pt}}p{#1}}
\newcolumntype{C}[1]{>{\centering\arraybackslash\sloppy\hspace{0pt}}p{#1}}
\newcolumntype{R}[1]{>{\raggedleft\arraybackslash\sloppy\hspace{0pt}}p{#1}}
\newcommand{\capqhdr}[2]{\begin{tabular}[t]{@{}#1@{}}#2\end{tabular}}
\newsavebox{\capqtabbox}
\newcommand{\capqfitbox}[1]{\sbox{\capqtabbox}{#1}\ifdim\wd\capqtabbox>\linewidth\resizebox{\linewidth}{!}{\usebox{\capqtabbox}}\else\usebox{\capqtabbox}\fi}
\newenvironment{mdpiwidefig}{\begin{adjustwidth}{-1.4cm}{0cm}}{\end{adjustwidth}}

\newcommand{\fiTitle}[1]{\gdef\@fiTitle{#1}}
\newcommand{\fiAuthor}[1]{\gdef\@fiAuthor{#1}}
\newcommand{\fiAffil}[1]{\gdef\@fiAffil{#1}}
\newcommand{\fiCorresp}[1]{\gdef\@fiCorresp{#1}}
\newcommand{\fiAbstract}[1]{\gdef\@fiAbstract{#1}}
\newcommand{\fiKeywords}[1]{\gdef\@fiKeywords{#1}}
\newcommand{\makefipaperheader}{%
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
\newcommand{\mdpiBackItem}[2]{\vspace{4pt}\noindent\textbf{#1:} {\small #2}\par}
\endinput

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
