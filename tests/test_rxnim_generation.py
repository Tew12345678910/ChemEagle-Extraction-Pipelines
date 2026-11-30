from types import SimpleNamespace

import torch
from torch import nn

from rxnim.pix2seq.transformer import Transformer


class ScheduledClassifier(nn.Module):
    """Choose the same coordinate until a planned EOS."""

    def __init__(self, eos_id):
        super().__init__()
        self.eos_id = eos_id
        self.step = 0

    def forward(self, states):
        logits = states.new_zeros((*states.shape[:-1], 8))
        logits[..., 0] = 1
        if self.step == 0:
            logits[1, :, self.eos_id] = 2
        if self.step == 2:
            logits[2, :, self.eos_id] = 2
        self.step += 1
        return logits


def test_generation_keeps_capped_prefix_and_ends_at_first_eos():
    eos_id = 6
    decoder = Transformer(
        d_model=2, nhead=1, num_encoder_layers=0, num_decoder_layers=0,
        num_vocal=8, pred_eos=True,
        tokenizer=SimpleNamespace(EOS_ID=eos_id, output_constraint=False),
    ).eval()
    decoder.vocal_classifier = ScheduledClassifier(eos_id)
    raster_features = torch.zeros(3, 2, 1, 1)
    image_mask = torch.zeros(3, 1, 1, dtype=torch.bool)

    with torch.inference_mode():
        sequences, scores = decoder(raster_features, None, image_mask, raster_features, max_len=5)

    assert [tokens.tolist() for tokens in sequences] == [[0] * 5, [], [0] * 2]
    assert [len(s) for s in scores] == [5, 0, 2]
