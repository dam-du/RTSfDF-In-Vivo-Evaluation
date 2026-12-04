# RTSfDF: In Vivo Evaluation

Revisiting Target Selection for Directed Fuzzing (RTSfD). This project consists of three independent experiments:

-  **Experiment 1:** Coverage-Guided vs. Directed Fuzzers

-  **Experiment 2:** Effect of Dilution on Titan

-  **Experiment 3:** Target Selection on Titan

  The experiment data for the thesis can be found inside **thesis_experiment_data** folder. 

## Setup

  

Before running any of the experiments, execute the following command from the project root directory: `bash setup.sh`

This script prepares all three experiments by cloning the required Magma repositories and applying the necessary patches to the targets.
***Important:** All experiments are designed to run independently and can be executed separately.*

  

## Experiment 1: Coverage-Guided vs. Directed Fuzzers

  

This experiment compares the performance of coverage-guided fuzzers (AFL and AFL++) with directed fuzzers (AFLGo, Beacon, and Titan).

The experiment uses two different versions of Magma:

-  `experiment1/magma`: The official Magma repository with Titan integrated, used for AFL, AFL++, and Titan.

-  `experiment1/magma-directed`: The directed-Magma repository from VUSec, used for AFLGo and Beacon.

The `captainrc` configuration files for both repositories are already prepared. Therefore, it is sufficient to execute the corresponding `run.sh` script from the `tools/captain` directory of each repository.

This will automatically build the required components and launch the configured fuzzing campaigns.

## Experiment 2: Effect of Dilution on Titan

This experiment looks at the effect of target dilution on Titan by running a number of fuzzing campaigns under various dilution scenarios. It's restricted to the targets that Titan actually got to in the original fuzzing campaigns of Experiment 1.
 
The targets and their associated decoys are all pre-defined (though of course can be extended if required). You don't need to run Experiment 1 first.

### Running the Experiment
1. Execute `e2.sh` from correspondent `experiment2/magma_dilution/tools/captain/` folder.
2. The script copies the pre-generated decoys into the appropriate target directories so that dilution can be applied.
3. Once the decoys are all ready, inside `experiment2/magma_dilution/tools/captain/` execute `run.sh` to build and kick off the fuzzing campaigns.

### Decoy Generation

The decoys used in this experiment are selected on the basis of their function depth with respect to the ground truth (GT). Function depth is measured from the program entry point (LLVMFuzzerTestOneInput or main).
Alternatively decoys can be picked on the basis of their shortest call graph distance from the GT function. That gives a more direct measure of structural proximity to the GT.
Both of these measurements can be derived from the LLVM bitcode (the .bc) that's produced when you're building the target as part of a fuzzing campaign. After building the target, a Docker image is available. For example, to access the libpng target:
```
docker run -it --entrypoint /bin/bash magma/titan/libtiff007
```
Inside the container, locate the corresponding bitcode file:
```
find . -type f -name "*.bc"
```
Use the one that match your project and program name. As example we have following for **libtiff007** with **tiffcp**:

    ./magma_out/output-tiffcp/tiffcp.bc

In short the bitcode can be converted into human-readable LLVM IR using `llvm-dis`:

    llvm-dis target.bc -o tiffcp.ll

After that the function call graph can also be generated using LLVM's `opt` command:

    opt -dot-callgraph -disable-output target.bc

The resulting LLVM IR and call graph can be used to identify appropriate decoy functions. We also prepared a ready function that can help with the decoy generation. With the bitcode file and cstest ready, you can run following command:

    python3 generate_targets.py libxml2017  

## Dilution Configurations

  

For this experiment, decoys are selected based on the following depth criteria, with random selection among eligible candidates:

  
| Configuration  | Number of Decoys | Description |
|--|--|--|
| minus1 | 1 | Function with a depth of GT -1
| plus1 | 1 | Function with a depth of GT +1
| far1 | 1 | Function with a large depth difference from GT
| far5 | 5 | Five functions with a large depth difference from GT
| far10 | 10 | Ten functions with a large depth difference from GT
  
The Far configs are geared towards the functions with the greatest absolute depth difference from the GT. If there's no eligible function at exactly GT depth - 1 or GT depth + 1 then the closest available depth in the corresponding direction is used, with equal depth as a fallback.

The Far configurations are nested:
- Far5 contains all the decoys from Far1.
- Far10 contains all the decoys from Far5.

We suspect that decoys further away from the GT will have a more detrimental effect on Titan's performance. To investigate the effect of having more distant decoys we use three different dilution sizes (1, 5 and 10).


### Depth and Distance Analysis

During writting the thesis we have realized, that maybe it is harder to see the effect of dilution only based on the depth of functions, because some functions might not really have relation to the GT. For that reason we analyse its distance by counting the distance of the functions to GT.

To calculate their depth and distance run:

    python3 call_distance.py libpng003

The scripts will calculate:
- Function depth from program entry point.
- Shortest undirected call graph distance from the GT function.
- The shortest path from the GT to each decoy function.
- Mean depth and mean distance for each dilution configuration (rounded).

The results are stored in the coresponding project's `results/` directory:
- `distances.csv`
- `summary.csv`

The depths and distances that are calculated are based on a static call graph analysis and do not necessarily represent the actual calls that are made at runtime. This calculation is adapted / based on [AFLGo distance calculation](https://github.com/aflgo/aflgo/blob/master/distance/distance_calculator/distance.py) . 
  

## [WIP] Experiment 3: Target Selection on Titan

***This section will be updated......***
This experiment investigates the effect of different target selection methods on Titan using Magma.

It is based on the paper _SoK: Where to Fuzz?_ and aims to reimplement its Leopard scoring function. In addition to Leopard, we implement two alternative target selection methods: ECOD and Random. The objective is to compare the effectiveness of these three target selection methods.

To run this experiment:
1. Execute `e3.sh` to prepare the selected targets.
2. Once the targets have been prepared, execute `experiment3/magma_replacement/tools/captain/run.sh` to build and launch the fuzzing campaigns.