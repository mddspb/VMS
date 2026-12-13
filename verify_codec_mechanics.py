from RosetteVolvelleCodec import RosetteVolvelleCodec


def test_roundtrip(period: int, n_words: int = 20):
    print(f"\n=== 1. КРУГЛЫЙ ТЕСТ (encode -> decode) ПРИ STOPPER_PERIOD = {period} ===")
    enc = RosetteVolvelleCodec(use_rosette_graph=True)
    dec = RosetteVolvelleCodec(use_rosette_graph=True)
    enc.STOPPER_PERIOD = period
    dec.STOPPER_PERIOD = period

    # Фиксируем тестовую последовательность узлов (включая dain/daiin на канале r1=4)
    sequence = [(i * 19) % 216 for i in range(n_words)]
    r1_channel = 4  # 'd' / 'da'

    matches = 0
    for idx, target_node in enumerate(sequence):
        word = enc.encode_node(target_node, prefix_mod=r1_channel, stateful=True, homophonic=True)
        out = dec.decode_word(word, is_new_entry=False, is_long_gallows=False)
        ok = (out["node_id"] == target_node)
        if ok:
            matches += 1
        if idx < 6 or idx in (16, 17, 18):
            print(
                f"  Шаг {idx:2d}: target={target_node:3d} -> EVA='{word:<10}' "
                f"-> decoded={out['node_id']:3d} (stopper={out['stopper']}) | {'OK' if ok else 'MISMATCH!'}"
            )

    print(f"Итого совпадений: {matches}/{n_words} ({100 * matches / n_words:.1f}%)")


def test_repetition_streak():
    print("\n=== 2. ТЕСТ НА ПОВТОРЫ ('daiin' 3 раза подряд) ===")
    dec = RosetteVolvelleCodec(use_rosette_graph=True)
    for i in range(3):
        out = dec.decode_word("daiin", is_new_entry=False)
        print(
            f"  Повтор {i+1}: word='daiin' -> node_id={out['node_id']:3d} | "
            f"raw_r1.r2.r3.r4={out['code']} | nomenclator_R1={out['prefix_mod']+1} | "
            f"stopper={out['stopper']} (repeat_streak={dec._repeat_streak})"
        )


if __name__ == "__main__":
    test_roundtrip(period=1)
    test_roundtrip(period=17)
    test_repetition_streak()
