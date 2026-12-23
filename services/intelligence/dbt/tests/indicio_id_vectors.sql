-- Precomputed independently from literal AD-19 strings, including UTF-8 and duplicate keys.
with vectors(rule_id, politician_id, keys, expected) as (
    values
        ('r', 'p', ['a'], '8e0b89ab1c005a197ab8f5de9aab014611a57c043beb768bf047bd0999b57342'),
        ('r', 'p', ['á','b','A'], '958baa8858de3df2ffdd283287000b5abe8ecd2fc698c055e6b4ab5a3de7dae4'),
        ('r', 'p', ['A','á','b'], '958baa8858de3df2ffdd283287000b5abe8ecd2fc698c055e6b4ab5a3de7dae4'),
        ('r', 'p', ['b','á','b','A'], '0c4cbd9c7e6f480b32932f66482a792e55c3c24ac9a3e3a6bca135223f78ae30'),
        ('r', 'p', ['b'], '3eeb5cfdb49578eb467e6dbd21fc6a1dfa3c9a8ca3af12c06001aaa4375add8d'),
        ('s', 'p', ['a'], 'a11b944321637c5a6c5ebc065755a380be71e82a261878aa856d716e89d2ae38'),
        ('r', 'q', ['a'], 'ef94f7e0179c44ef9ca593729a153545c04426a94c58f32644d944cb0d094cf7')
)
select * from vectors
where {{ indicio_id('rule_id', 'politician_id', 'keys') }} is distinct from expected
