FROM ubuntu:24.04
LABEL maintainer="CAPQ-Pareto V9 IEEE TDSC Reproducibility Package"
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y \
    build-essential cmake git python3 python3-pip python3-matplotlib python3-numpy python3-aioquic \
    libssl-dev iproute2 postgresql postgresql-contrib texlive-full && rm -rf /var/lib/apt/lists/*
WORKDIR /workspace/CAPQ-Pareto-V9-TDSC
COPY . /workspace/CAPQ-Pareto-V9-TDSC
CMD ["bash", "10_reproducibility_container/reproduce_all_v9.sh"]
