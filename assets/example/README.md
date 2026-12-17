# Mean of four synthetic scores

English · [繁體中文](README.zh-TW.md) · [Quickstart](#quickstart) · [Check](#check) · [Citation](#citation)

Check an average by hand, then compare it with Python. No installation beyond Python is required.

![The mean of 2, 4, 6 and 8 is 5.](assets/result.svg)

The four scores total 20. Dividing by 4 gives 5.

## Features

1. **Run the script.** Use the command below in the example folder.
2. **Read the line.** N counts the scores. The second field is their arithmetic mean.

![Run python3 mean.py to print N=4 mean=5.](assets/figure-1.svg)

*Figure 1. Typeset command and observed output, using synthetic scores.*

## Architecture

![The Python script reads four constants and writes one line to standard output.](assets/figure-2.svg)

The script passes four scores to statistics.mean and obtains their count with len. All values stay in one process.

## Quickstart

Use Python 3.10 or newer. Open a terminal in the directory containing [mean.py](mean.py)

```sh
python3 mean.py
```

```text
N=4 mean=5
```

The script returns exit code 0.

## Boundaries

Scores are fixed in the source. The example reads no survey data and accepts no input file.

## Check

```sh
python3 check.py
```

Expect PASS N=4 mean=5 and exit code 0. [The check](check.py) uses direct arithmetic.

## Related projects

**Local comparison**

![The mean function and direct arithmetic both give 5 for the same four scores.](assets/figure-3.svg)

On 2026-12-18 we ran both scripts with the same synthetic scores, 2, 4, 6 and 8. The check computes the expected line independently and compares it with the program's output and exit status.

| Source | Method | Result |
|---|---|---|
| [mean.py](mean.py) | Call `statistics.mean` | `N=4 mean=5` |
| [check.py](check.py) | Divide the sum by the count, 20 ÷ 4 | `PASS N=4 mean=5` |

## Changelog

[Change record](CHANGELOG.md) · This exercise has no separate release.

## Citation

[CITATION.cff](CITATION.cff) · The author is fictional.

### APA

```text
Example Research Group. Mean of four synthetic scores [Computer software]
```

### BibTeX

```bibtex
@software{Example_Research_Group_Mean_of_four,
author = {{Example Research Group}},
title = {{Mean of four synthetic scores}}
}
```

## Star History

This exercise has no separate GitHub repository or star history.

## License

See the distribution’s license for reuse terms. [About the sample](NOTICE.md)
