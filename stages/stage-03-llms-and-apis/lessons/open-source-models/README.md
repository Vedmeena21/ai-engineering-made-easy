# Open Source (Llama, DeepSeek, Qwen)

## The idea in a paragraph

An open-weight model is one whose trained parameters you can download and run yourself. Llama, DeepSeek and Qwen are families with downloadable releases, often loosely called open source, which is stricter than it sounds (see below). Holding the file gives you control over where the model runs, which version keeps running and how you adapt it. It does not automatically give you the training data, the training code, or permission to do anything you like with it. So check two things before building around one: what the licence and use policy of this exact release allow, and whether your hardware can hold the weights, plus the memory that grows while the model works, for all the requests you expect at once.

## How it works

### What arrives in a release

The weights are the learned numbers, and without them there is nothing to run. They are not enough alone. You also need a description of the architecture, a configuration file, a tokenizer and, for chat models, a chat template that turns a conversation into the exact text layout the model expects. A wrong template often raises no error; the answers simply get worse. Inference code then performs the computation, supplied either by the vendor or by a community runtime. A licence, and sometimes a separate use policy, comes with them.

A family is a vendor's line of related models, not a single thing. Releases inside one line can differ in size, in design, in the kinds of input they accept and in licence terms. Base models continue whatever text you give them; instruction-tuned models are trained to follow requests. A model derived or distilled from another may carry conditions from the one it came from.

A download can also be unsafe. Some weight file formats, and custom loading code bundled with some repositories, can run code on your machine as the model loads. Take files from the publisher's own account, prefer formats that hold only data, and read any bundled code before allowing it to run.

### What "open" includes and leaves out

"Open weight" describes one thing: the parameters are available. "Open source AI", as the Open Source Initiative (OSI) defines it, asks for more. People must be free to use, study, modify and share the system, and they must get what is needed to modify it: detailed information about the training data, the complete code used to process data, train and run the model, and the parameters, all under suitable open terms. The definition does not strictly require every training item to be handed over, but data that cannot be shared still has to be described. Some argue that is too weak.

Two consequences follow. A permissive licence on the weights alone does not make a release meet that definition, because the data information and training code may still be missing. And the word "open" in a product announcement is a description, not a test.

### Licences differ

Licences differ between families, and between releases and sizes within one family. Some releases use standard permissive licences such as MIT or Apache, which still require you to keep notices. Others use custom licences written by the vendor. Depending on the release, custom terms may:

- require a separate licence or extra steps once a business passes a certain scale;
- restrict particular businesses, such as selling access to the model itself;
- require a visible credit, a notice file or a name prefix on derived models;
- impose use restrictions that you may have to pass on to your own users;
- limit rights by region for some kinds of model;
- set conditions on using the model or its outputs to train or improve another model;
- allow only non-commercial work such as research or evaluation.

Some of these conditions live in the use policy, so reading only the licence file can miss them. Read the licence and use policy of the exact release you download, and of its base model if it is derived. This is not legal advice.

### Size and quantisation

Parameter count sets the scale of a model. The bytes needed for the weights are the parameter count times the bits per weight, divided by eight. At 16 bits each parameter takes two bytes, at 8 bits one byte, and at 4 bits half a byte. As an invented example, 6 billion parameters at 4 bits come to about 3 GB. GB means a billion bytes and GiB means 2 to the power 30, so say which you use.

Quantisation stores the numbers with fewer bits. Methods such as GPTQ and AWQ shrink the weights, and some use sample data to decide which values need the most protection. It saves memory and sometimes time, though some setups run slower. Lower bit widths tend to cost more answer quality. The size of the loss varies between models and jobs, so compare versions on your own examples. Real files also differ from the simple sum, because some tensors stay at higher precision and the format adds scales and metadata. Start from a high-precision copy, since quantising an already quantised file can do serious damage. GGUF, used by llama.cpp, packs weights and metadata into one file.

### What has to fit in memory

Total memory is the weights, plus the KV cache, plus working space for the runtime.

The weights stay the same size whatever the traffic, but the KV cache grows. As the model reads a prompt, every layer stores a key vector and a value vector for each token, so that later steps do not recompute them. Each generated token adds another entry. Each request being served at the same time needs its own entries. For a plain full cache:

```text
kv_bytes = 2 x layers x kv_heads x head_dim x tokens x requests x bytes_per_value
```

The 2 covers key and value. `tokens` means prompt plus generated text. `kv_heads` is the number of key and value heads, which in grouped-query attention is smaller than the number of query heads, so using the query count overestimates. Other cache and attention designs change the formula. Weight quantisation leaves it unchanged, since cache precision is set separately.

Working space covers activations, scratch buffers and the runtime's own allocations. No fixed percentage fits it, so measure. Some runtimes reserve the cache up front at a fixed maximum, others grow it as needed, and a busy server that runs short may queue or interrupt requests. A long advertised context length may be more than your machine can afford, and a runtime's default may be much shorter.

### Fitting is not the same as being fast

A model can pass the memory check and still be too slow to use. Speed depends on how fast the hardware moves data out of memory as well as how fast it computes. Reading a prompt and generating a reply also behave differently: prompt tokens can be processed together, while reply tokens come one at a time. Measure both delays with your own prompt lengths and the number of simultaneous requests you expect.

### Mixture of experts

In a mixture of experts (MoE) model, some layers hold several alternative feed-forward blocks, called experts, and a router sends each token to only a few of them. Compute per token follows the parameters that are active. Memory follows the total, because the next token may be routed to any expert. Shared parts such as attention run for every token. A MoE can therefore be quick for its size and still be too large for your hardware. Keeping some experts in slower memory is possible, at a cost in speed.

### Running it: local, hosted or a closed API

Local means your own computer or servers. llama.cpp and Ollama suit single machines, and vLLM is built for serving many requests. A model can sit entirely on the GPU, entirely in system memory, or be split between them. Splitting, or using the CPU alone, is usually much slower. You also take on updates, monitoring, safety filtering, uptime and security. Data stays with you only if the tool really runs locally, and some local tools also offer cloud models, so check the setting.

Hosted means a provider runs an open-weight model for you, billed by use or as a dedicated endpoint. You manage no hardware, but prompts leave your systems, so read the retention and training terms. Providers may serve the same model name with different precision, context limits or templates. Moving to another provider or your own machines later stays possible. The model's licence continues to apply.

Lean towards open weights when data may not leave your network, when you need a fixed version you can keep, when you want to fine-tune or inspect the model, when you need offline or edge use, or when steady high volume justifies hardware. Lean towards a closed API when you are still finding out whether the product works, when traffic is low or spiky, when nobody is available to run servers, or when a closed model does clearly better on your test set. Self-hosting is not automatically cheaper, because idle machines and engineering time count.

## A small version in code

The code below estimates whether a model fits a memory budget. It is in [code/](code/) as `open_model_fit.py`, needs only Python, no downloads and no key, and runs from inside `code/` with `python3 open_model_fit.py`. The blocks below are excerpts from it, so helpers such as the input check are not shown. Every model shape and number in it is invented, and every result is an estimate. These are the two core formulas:

```python
def weight_bytes(parameters, bits):
    """Bytes for the weights alone. Real files differ a little."""
    _positive_ints(parameters=parameters, bits=bits)
    return parameters * bits / 8
```

```python
def kv_cache_bytes(layers, kv_heads, head_dim, tokens, requests, bytes_per_value):
    """Plain full cache: one key and one value per layer, head, token and request."""
    _positive_ints(layers=layers, kv_heads=kv_heads, head_dim=head_dim,
                   tokens=tokens, requests=requests, bytes_per_value=bytes_per_value)
    return 2 * layers * kv_heads * head_dim * tokens * requests * bytes_per_value
```

The `fit` function adds the parts and applies an assumed headroom of 20 percent. That figure is a placeholder chosen for the example, not a measured rule:

```python
def fit(shape, budget_bytes, headroom=ASSUMED_HEADROOM):
    """Return each part, the total and a verdict. Uses total parameters only."""
    if budget_bytes <= 0:
        raise ValueError("budget_bytes must be positive")
    if headroom < 0:
        raise ValueError("headroom must not be negative")
    weights = weight_bytes(shape["parameters"], shape["bits"])
    cache = kv_cache_bytes(shape["layers"], shape["kv_heads"], shape["head_dim"],
                           shape["tokens"], shape["requests"], shape["bytes_per_value"])
    extra = (weights + cache) * headroom
    total = weights + cache + extra
    return {"weights": weights, "cache": cache, "headroom": extra,
            "total": total, "fits": total <= budget_bytes}
```

The first invented shape has 6 billion parameters at 4 bits, 24 layers, 8 key and value heads of size 128, a 16-bit cache and 8,192 tokens, against a budget of 8 GB. The second run changes only the number of requests to four:

```text
Dense model, 1 request (invented shape, estimates)
  budget: 8.00 GB = 7.45 GiB
  weights     3.00 GB    2.79 GiB
  cache       0.81 GB    0.75 GiB
  headroom    0.76 GB    0.71 GiB (assumed 20%)
  total       4.57 GB    4.25 GiB
  verdict: fits

Dense model, 4 requests (invented shape, estimates)
  budget: 8.00 GB = 7.45 GiB
  weights     3.00 GB    2.79 GiB
  cache       3.22 GB    3.00 GiB
  headroom    1.24 GB    1.16 GiB (assumed 20%)
  total       7.47 GB    6.95 GiB
  verdict: fits
```

The cache grows fourfold and overtakes the weights. The total still fits, but narrowly, on an assumed headroom. The third run uses a second invented shape: a MoE with 40 billion parameters in total and 6 billion active per token, with the other settings the same as in the first run:

```text
Mixture of experts, 1 request (invented shape, estimates)
  budget: 8.00 GB = 7.45 GiB
  weights    20.00 GB   18.63 GiB
  cache       0.81 GB    0.75 GiB
  headroom    4.16 GB    3.88 GiB (assumed 20%)
  total      24.97 GB   23.25 GiB
  verdict: does not fit
  active weights only would be 3.00 GB (wrong for memory); all weights are 20.00 GB
```

Counting only the active parameters would have suggested a comfortable fit.

To see why fewer bits can cost quality, the file also rounds eight made-up values to integers that share one scale, restores them, and measures the average difference:

```python
def quantise(values, bits):
    """Symmetric rounding to signed integers. Returns the integers and the scale."""
    _positive_ints(bits=bits)
    if bits < 2:
        raise ValueError("bits must be at least 2")
    if not values:
        raise ValueError("values must not be empty")
    top = 2 ** (bits - 1) - 1
    scale = max(abs(v) for v in values) / top or 1.0
    return [round(v / scale) for v in values], scale


def dequantise(integers, scale):
    return [i * scale for i in integers]


def mean_error(values, bits):
    """Average absolute difference after a round trip."""
    restored = dequantise(*quantise(values, bits))
    return sum(abs(a - b) for a, b in zip(values, restored)) / len(values)
```

```text
Rounding toy weights (mean absolute error)
  8 bits: error 0.0012  integers [127, -59, 10, -123, 46, 78, -18, 3]
  4 bits: error 0.0300  integers [7, -3, 1, -7, 3, 4, -1, 0]
  2 bits: error 0.1688  integers [1, 0, 0, -1, 0, 1, 0, 0]
```

At 2 bits most toy values collapse to zero. This shows rounding error only, not how a real model's answers change; real methods are more careful.

## Where it goes wrong

- **Reading "open weight" as "open source" or "no conditions".** Downloading a file settles neither question.
- **Judging fit by file size.** The cache and working space also need room.
- **Using query heads in the cache formula.** With grouped-query attention this inflates the estimate.
- **Sizing a MoE by its active parameters.** All experts have to be held somewhere.
- **Loading any upload that has the right name.** Check who published it and what code it runs.
- **Assuming "local tool" means private.** Check whether the chosen model runs on your machine.
- **Forgetting who owns safety.** A publisher cannot practically pull back downloaded copies or watch their use, so filtering and monitoring are your work. Keeping a copy does not mean keeping permission, since a licence can end.

## Check yourself

1. What do you get with open weights, and what might be missing?
2. What does the OSI definition of open source AI ask for beyond the weights?
3. Can one licence be assumed for every model in a family?
4. Roughly how much memory do the weights of an invented 5 billion parameter model need at 8 bits?
5. What makes the KV cache grow, and does quantising the weights shrink it?
6. Why does a mixture of experts model need memory for more than its active parameters?
7. Give one reason to prefer a closed API and one to prefer open weights.
8. Why should a hosted open-weight model be tested on your own examples, even if you know the model name well?

<details>
<summary>Answers</summary>

1. You get the trained parameters, normally with what is needed to run them. Training data, training code and unrestricted rights may be missing.
2. Detailed data information and the full code for processing, training and running, with terms that allow use, study, modification and sharing.
3. No. Read the licence and use policy of the exact release, and of its base model if derived.
4. About 5 GB as an estimate, plus some format overhead. The cache and working space come on top.
5. Tokens and concurrent requests. No, cache precision is set separately.
6. The router may send the next token to any expert, so all of them must be held, or fetched from slower memory at a cost in speed.
7. A closed API suits low or spiky traffic with nobody to run servers. Open weights suit data that must stay on your network.
8. The provider may use different precision, context limits or templates, any of which can change the answers.

</details>
