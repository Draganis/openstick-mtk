#!/usr/bin/env python3
"""Offline-only patch transaction simulation. No device or network transport."""
import importlib.util
import pathlib
import sys
import hashlib
from dataclasses import dataclass
spec = importlib.util.spec_from_file_location('planner', pathlib.Path(__file__).with_name('plan-wmt-patches.py'))
p = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = p
spec.loader.exec_module(p)

@dataclass(frozen=True)
class Step:
    sequence: int
    phase: str
    tx: bytes
    ack: bytes

def plan(blobs, expected_hashes):
    entries = p.ordered_set(blobs)
    if tuple(hashlib.sha256(b).hexdigest() for _, b in entries) != tuple(expected_hashes):
        raise ValueError('patch digest mismatch')
    steps = []
    for h, b in entries:
        for i, frame in enumerate(p.address_frames(p.launcher_address(h)), 1):
            steps.append(Step(h.sequence, f'address-{i}', frame, p.ADDRESS_ACK))
        for i, frame in enumerate(p.fragments(b[28:]), 1):
            steps.append(Step(h.sequence, f'fragment-{i}', frame, p.ACK))
        steps.append(Step(h.sequence, 'reset', p.RESET_FRAME, p.RESET_ACK))
    return tuple(steps)

class Simulation:
    def __init__(self, fail_at=None, failure=None):
        self.fail_at, self.failure = fail_at, failure
        self.sent = []
    def exchange(self, step):
        self.sent.append(step.tx)
        if len(self.sent) == self.fail_at:
            if self.failure == 'timeout':
                raise TimeoutError('simulated timeout')
            if self.failure == 'truncated':
                return step.ack[:-1]
            return step.ack[:-3] + bytes([step.ack[-3] ^ 1]) + step.ack[-2:]
        # Synthetic peer only; not an independent hardware protocol oracle.
        return step.ack

def run(blobs, expected_hashes, peer):
    if type(peer) is not Simulation:
        raise TypeError('offline simulation only')
    steps = plan(blobs, expected_hashes)
    for i, step in enumerate(steps, 1):
        try:
            reply = peer.exchange(step)
            if reply != step.ack:
                raise ValueError('ACK mismatch')
        except (ValueError, TimeoutError) as e:
            raise RuntimeError(f'abort step {i}, patch {step.sequence}, {step.phase}: {e}') from e
    return steps

def main():
    blobs = [p.synthetic(50272, 1), p.synthetic(123388, 2)]
    hashes = [hashlib.sha256(b).hexdigest() for b in blobs]
    peer = Simulation()
    steps = run(blobs[::-1], hashes, peer)
    assert len(steps) == 181 and len(peer.sent) == 181
    assert sum(len(s.tx) for s in steps) == 175711
    for seq, n in [(1, 51), (2, 124)]:
        group = [s for s in steps if s.sequence == seq]
        assert len(group) == n + 3
        assert [s.phase for s in group[:2]] == ['address-1', 'address-2'] and group[-1].phase == 'reset'
        assert b''.join(p.decode(s.tx)[1] for s in group[2:-1]) == blobs[seq-1][28:]
    for i in range(1, len(steps)+1):
        for failure in ('timeout', 'truncated', 'wrong-ack'):
            peer = Simulation(i, failure)
            try: run(blobs, hashes, peer)
            except RuntimeError: assert len(peer.sent) == i
            else: raise AssertionError('fault accepted')
    for bad, digests in [(blobs[:1], hashes), ([blobs[0], blobs[0]], hashes), ([blobs[0], blobs[1]+p.MARK], hashes), (blobs, ['0'*64]*2)]:
        peer = Simulation()
        try: run(bad, digests, peer)
        except ValueError: assert not peer.sent
        else: raise AssertionError('invalid input accepted')
    print('PASS: 181 transactions, 175711 TX bytes, 543 injected faults, 4 zero-TX preflight refusals')

if __name__ == '__main__':
    main()
