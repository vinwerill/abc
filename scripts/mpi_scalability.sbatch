#!/usr/bin/env bash
#SBATCH --job-name=aig-mpi
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=4
#SBATCH --time=00:30:00
#SBATCH --output=aig-mpi-%j.log
# No partition/account is guessed: set them with sbatch arguments.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from the repository root}"
bash scripts/mpi_multi_node.sh "${SUITE:-strong}"
