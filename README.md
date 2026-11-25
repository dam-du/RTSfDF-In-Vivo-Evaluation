# RTSfDF: In Vivo Evaluation
Revisiting Target Selection for Directed Fuzzing (RTSfD). This project consists of three independent experiments:
-   **Experiment 1:** Coverage-Guided vs. Directed Fuzzers
-   **Experiment 2:** Effect of Dilution on Titan
-   **Experiment 3:** Target Selection on Titan    

## Setup

Before running any of the experiments, execute the following command from the project root directory:

`bash setup.sh`

This script prepares all three experiments by cloning the required Magma repositories and applying the necessary patches to the targets.
***Important:** All experiments are designed to run independently and can be executed separately.*

## Experiment 1: Coverage-Guided vs. Directed Fuzzers

This experiment compares the performance of coverage-guided fuzzers (AFL and AFL++) with directed fuzzers (AFLGo, Beacon, and Titan).

The experiment uses two different versions of Magma:
-   `experiment1/magma`: The official Magma repository with Titan integrated, used for AFL, AFL++, and Titan.
-   `experiment1/magma-directed`: The directed-Magma repository from VUSec, used for AFLGo and Beacon.

The `captainrc` configuration files for both repositories are already prepared. Therefore, it is sufficient to execute the corresponding `run.sh` script from the `tools/captain` directory of each repository.

This will automatically build the required components and launch the configured fuzzing campaigns.

## Experiment 2: Effect of Dilution on Titan

This experiment investigates the effect of dilution on Titan by running multiple fuzzing campaigns under different dilution configurations.

The targets are limited to those that Titan successfully reached during our original fuzzing campaigns in Experiment 1. These targets are already predefined but can be extended if needed. Running Experiment 1 beforehand is not required.

To run this experiment:
1.  Execute `e2.sh` to generate the decoys required for dilution.    
2.  Once the decoys have been generated, execute `experiment2/magma_dilution/tools/captain/run.sh` to build and launch the fuzzing campaigns.
    

The decoy generation step must be completed before starting the fuzzing campaigns.

## Experiment 3: Target Selection on Titan

This experiment investigates the effect of different target selection methods on Titan using Magma.

It is based on the paper _SoK: Where to Fuzz?_ and aims to reimplement its Leopard scoring function. In addition to Leopard, we implement two alternative target selection methods: ECOD and Random.

The objective is to compare the effectiveness of these three target selection methods.
To run this experiment:

1.  Execute `e3.sh` to prepare the selected targets.
2.  Once the targets have been prepared, execute `experiment3/magma_replacement/tools/captain/run.sh` to build and launch the fuzzing campaigns.
    
Similar to Experiment 2, the target preparation step must be completed before starting the fuzzing campaigns.