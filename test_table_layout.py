from table_layout_engine import (
    Cell, TableLayoutEngine, visualize_layout, TableLayout, LayoutCell
)


def test_simple_table():
    print("=== Test 1: Simple 3x3 Table ===")
    cells = [
        Cell("A1", 0, 0), Cell("B1", 0, 1), Cell("C1", 0, 2),
        Cell("A2", 1, 0), Cell("B2", 1, 1), Cell("C2", 1, 2),
        Cell("A3", 2, 0), Cell("B3", 2, 1), Cell("C3", 2, 2),
    ]
    engine = TableLayoutEngine()
    layout = engine.layout(cells)
    print(visualize_layout(layout))
    assert layout.num_rows == 3
    assert layout.num_cols == 3
    assert len(layout.layout_cells) == 9
    assert len(layout.holes) == 0
    print("PASSED\n")


def test_colspan():
    print("=== Test 2: Colspan (merged columns) ===")
    cells = [
        Cell("Header spanning 3 cols", 0, 0, colspan=3),
        Cell("A2", 1, 0), Cell("B2", 1, 1), Cell("C2", 1, 2),
        Cell("A3", 2, 0), Cell("B3", 2, 1), Cell("C3", 2, 2),
    ]
    engine = TableLayoutEngine()
    layout = engine.layout(cells)
    print(visualize_layout(layout))
    assert layout.num_rows == 3
    assert layout.num_cols == 3
    header = [lc for lc in layout.layout_cells if lc.row == 0 and lc.col == 0][0]
    assert header.cell.colspan == 3
    assert abs(header.width - sum(layout.column_widths)) < 0.01
    print("PASSED\n")


def test_rowspan():
    print("=== Test 3: Rowspan (merged rows) ===")
    cells = [
        Cell("Vert merged", 0, 0, rowspan=3), Cell("B1", 0, 1), Cell("C1", 0, 2),
        Cell("B2", 1, 1), Cell("C2", 1, 2),
        Cell("B3", 2, 1), Cell("C3", 2, 2),
    ]
    engine = TableLayoutEngine()
    layout = engine.layout(cells)
    print(visualize_layout(layout))
    assert layout.num_rows == 3
    assert layout.num_cols == 3
    vert_cell = [lc for lc in layout.layout_cells if lc.row == 0 and lc.col == 0][0]
    assert vert_cell.cell.rowspan == 3
    assert abs(vert_cell.height - sum(layout.row_heights)) < 0.01
    print("PASSED\n")


def test_both_span():
    print("=== Test 4: Both rowspan and colspan ===")
    cells = [
        Cell("Big 2x2 cell", 0, 0, rowspan=2, colspan=2), Cell("C1", 0, 2),
        Cell("C2", 1, 2),
        Cell("A3", 2, 0), Cell("B3", 2, 1), Cell("C3", 2, 2),
    ]
    engine = TableLayoutEngine()
    layout = engine.layout(cells)
    print(visualize_layout(layout))
    assert layout.num_rows == 3
    assert layout.num_cols == 3
    big = [lc for lc in layout.layout_cells if lc.row == 0 and lc.col == 0][0]
    assert big.cell.rowspan == 2
    assert big.cell.colspan == 2
    assert abs(big.width - (layout.column_widths[0] + layout.column_widths[1])) < 0.01
    assert abs(big.height - (layout.row_heights[0] + layout.row_heights[1])) < 0.01
    print("PASSED\n")


def test_hole_detection():
    print("=== Test 5: Hole Detection ===")
    cells = [
        Cell("A1", 0, 0),
        Cell("C1", 0, 2),
        Cell("A3", 2, 0), Cell("B3", 2, 1), Cell("C3", 2, 2),
    ]
    engine = TableLayoutEngine()
    layout = engine.layout(cells)
    print(visualize_layout(layout))
    assert len(layout.holes) > 0
    holes_set = set(layout.holes)
    assert (0, 1) in holes_set
    assert (1, 0) in holes_set
    assert (1, 1) in holes_set
    assert (1, 2) in holes_set
    print(f"Detected holes: {layout.holes}")
    print("PASSED\n")


def test_conflict_detection():
    print("=== Test 6: Conflict Detection ===")
    cells = [
        Cell("A1", 0, 0, colspan=2),
        Cell("Conflict", 0, 1),
    ]
    engine = TableLayoutEngine()
    try:
        layout = engine.layout(cells)
        print("FAILED: Should have raised ValueError")
        assert False
    except ValueError as e:
        print(f"Correctly raised: {e}")
        print("PASSED\n")


def test_width_constraint_compress():
    print("=== Test 7: Width Constraint - Compress ===")
    cells = [
        Cell("Very long text that needs to wrap", 0, 0),
        Cell("Another column with some text", 0, 1),
    ]
    engine_natural = TableLayoutEngine()
    layout_natural = engine_natural.layout(cells)
    print("Natural layout:")
    print(visualize_layout(layout_natural))

    constrained_width = layout_natural.width * 0.6
    engine_constrained = TableLayoutEngine(available_width=constrained_width)
    layout_constrained = engine_constrained.layout(cells)
    print(f"\nConstrained to {constrained_width:.1f}:")
    print(visualize_layout(layout_constrained))

    assert abs(layout_constrained.width - constrained_width) < 0.01
    for lc in layout_constrained.layout_cells:
        if len(lc.cell.content) > 10:
            assert len(lc.wrapped_lines) >= 2
    print("PASSED\n")


def test_width_constraint_stretch():
    print("=== Test 8: Width Constraint - Stretch with Weights ===")
    cells = [
        Cell("A", 0, 0, weight=1.0),
        Cell("B", 0, 1, weight=2.0),
        Cell("C", 0, 2, weight=1.0),
    ]
    engine = TableLayoutEngine(available_width=400.0)
    layout = engine.layout(cells)
    print(visualize_layout(layout))
    assert abs(layout.width - 400.0) < 0.01
    assert layout.column_widths[1] > layout.column_widths[0]
    assert layout.column_widths[1] > layout.column_widths[2]
    print("PASSED\n")


def test_text_wrapping():
    print("=== Test 9: Text Wrapping Affects Row Height ===")
    cells = [
        Cell("Short", 0, 0),
        Cell("This is a very very very very very very long text that must wrap", 0, 1),
    ]
    engine = TableLayoutEngine(available_width=300.0)
    layout = engine.layout(cells)
    print(visualize_layout(layout))
    for lc in layout.layout_cells:
        if lc.col == 1:
            assert len(lc.wrapped_lines) >= 2
    assert layout.row_heights[0] > 20.0
    print("PASSED\n")


def test_rowspan_height_distribution():
    print("=== Test 10: Rowspan Height Distribution ===")
    cells = [
        Cell("Tall\nmulti\nline\ncell\nwith\nmany\nlines", 0, 0, rowspan=2),
        Cell("Short B1", 0, 1),
        Cell("Short B2", 1, 1),
    ]
    engine = TableLayoutEngine()
    layout = engine.layout(cells)
    print(visualize_layout(layout))
    tall_cell = [lc for lc in layout.layout_cells if lc.col == 0][0]
    total_row_height = layout.row_heights[0] + layout.row_heights[1]
    assert abs(tall_cell.height - total_row_height) < 0.01
    assert layout.row_heights[0] > 10
    assert layout.row_heights[1] > 10
    print("PASSED\n")


def test_colspan_width():
    print("=== Test 11: Colspan Width Driven by Content ===")
    cells = [
        Cell("This is a really wide header that spans everything", 0, 0, colspan=3),
        Cell("A2", 1, 0), Cell("B2", 1, 1), Cell("C2", 1, 2),
    ]
    engine = TableLayoutEngine()
    layout = engine.layout(cells)
    print(visualize_layout(layout))
    header = [lc for lc in layout.layout_cells if lc.row == 0][0]
    assert header.width > sum(layout.column_widths) * 0.95
    print("PASSED\n")


def test_empty_table():
    print("=== Test 12: Empty Table ===")
    engine = TableLayoutEngine()
    layout = engine.layout([])
    print(visualize_layout(layout))
    assert layout.num_rows == 0
    assert layout.num_cols == 0
    assert layout.width == 0.0
    assert layout.height == 0.0
    print("PASSED\n")


def test_zero_available_width():
    print("=== Test 13: Zero Available Width ===")
    cells = [Cell("Test", 0, 0)]
    engine = TableLayoutEngine(available_width=0.0)
    layout = engine.layout(cells)
    print(visualize_layout(layout))
    assert layout.width == 0.0
    print("PASSED\n")


def run_all_tests():
    tests = [
        test_simple_table,
        test_colspan,
        test_rowspan,
        test_both_span,
        test_hole_detection,
        test_conflict_detection,
        test_width_constraint_compress,
        test_width_constraint_stretch,
        test_text_wrapping,
        test_rowspan_height_distribution,
        test_colspan_width,
        test_empty_table,
        test_zero_available_width,
    ]
    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"FAILED: {test.__name__}")
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
            print()
    print(f"\n{'='*50}")
    print(f"Results: {passed} passed, {failed} failed out of {len(tests)}")
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    exit(0 if success else 1)
