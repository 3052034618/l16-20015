from dataclasses import dataclass
from typing import List, Dict, Tuple, Optional


@dataclass
class Cell:
    content: str
    row: int
    col: int
    rowspan: int = 1
    colspan: int = 1
    min_width: float = 0.0
    max_width: float = float('inf')
    weight: float = 1.0
    padding_x: float = 4.0
    padding_y: float = 2.0
    font_size: float = 12.0
    line_height: float = 1.4


@dataclass
class LayoutCell:
    cell: Cell
    x: float
    y: float
    width: float
    height: float
    wrapped_lines: List[str]
    row: int
    col: int


@dataclass
class TableLayout:
    width: float
    height: float
    column_widths: List[float]
    row_heights: List[float]
    layout_cells: List[LayoutCell]
    holes: List[Tuple[int, int]]
    num_rows: int
    num_cols: int


class TableLayoutEngine:
    CHAR_WIDTH_FACTOR = 0.6

    def __init__(
        self,
        available_width: Optional[float] = None,
        default_col_width: float = 80.0
    ):
        self.available_width = available_width
        self.default_col_width = default_col_width

    def _measure_text_width(self, text: str, font_size: float) -> float:
        return len(text) * font_size * self.CHAR_WIDTH_FACTOR

    def _wrap_text(
        self,
        text: str,
        max_width: float,
        font_size: float,
        padding_x: float
    ) -> List[str]:
        if not text:
            return ['']
        usable_width = max(1.0, max_width - 2 * padding_x)
        char_width = font_size * self.CHAR_WIDTH_FACTOR
        max_chars_per_line = max(1, int(usable_width / char_width))

        lines = []
        for paragraph in text.split('\n'):
            if not paragraph:
                lines.append('')
                continue
            words = paragraph.split(' ')
            current_line = ''
            for word in words:
                test_line = current_line + (' ' if current_line else '') + word
                if len(test_line) <= max_chars_per_line:
                    current_line = test_line
                else:
                    if current_line:
                        lines.append(current_line)
                    if len(word) > max_chars_per_line:
                        for i in range(0, len(word), max_chars_per_line):
                            lines.append(word[i:i + max_chars_per_line])
                        current_line = ''
                    else:
                        current_line = word
            if current_line:
                lines.append(current_line)
        return lines if lines else ['']

    def _compute_grid_dimensions(self, cells: List[Cell]) -> Tuple[int, int]:
        if not cells:
            return 0, 0
        max_row = max(c.row + c.rowspan - 1 for c in cells)
        max_col = max(c.col + c.colspan - 1 for c in cells)
        return max_row + 1, max_col + 1

    def _build_occupancy_grid(
        self,
        cells: List[Cell],
        num_rows: int,
        num_cols: int
    ) -> Tuple[List[List[Optional[Cell]]], List[Tuple[int, int]]]:
        grid = [[None for _ in range(num_cols)] for _ in range(num_rows)]
        holes: List[Tuple[int, int]] = []

        for cell in cells:
            for dr in range(cell.rowspan):
                for dc in range(cell.colspan):
                    r, c = cell.row + dr, cell.col + dc
                    if 0 <= r < num_rows and 0 <= c < num_cols:
                        if grid[r][c] is not None:
                            raise ValueError(
                                f"Conflict at ({r}, {c}): overlap detected")
                        grid[r][c] = cell

        for r in range(num_rows):
            for c in range(num_cols):
                if grid[r][c] is None:
                    holes.append((r, c))

        return grid, holes

    def _compute_natural_column_widths(
        self,
        cells: List[Cell],
        num_cols: int,
        occupancy: List[List[Optional[Cell]]]
    ) -> List[float]:
        natural_widths = [0.0] * num_cols

        for col in range(num_cols):
            for row in range(len(occupancy)):
                cell = occupancy[row][col]
                if cell is None:
                    continue
                if cell.col == col and cell.colspan == 1:
                    text_w = self._measure_text_width(
                        cell.content, cell.font_size)
                    min_w = max(cell.min_width, text_w + 2 * cell.padding_x)
                    natural_widths[col] = max(natural_widths[col], min_w)

        processed: set = set()
        for cell in cells:
            if cell.colspan > 1:
                key = (cell.row, cell.col, cell.rowspan, cell.colspan)
                if key in processed:
                    continue
                processed.add(key)
                text_w = self._measure_text_width(
                    cell.content, cell.font_size)
                total_natural = sum(
                    natural_widths[cell.col + dc]
                    for dc in range(cell.colspan))
                required = max(
                    cell.min_width, text_w + 2 * cell.padding_x)
                if required > total_natural:
                    deficit = required - total_natural
                    extra_per_col = deficit / cell.colspan
                    for dc in range(cell.colspan):
                        natural_widths[cell.col + dc] += extra_per_col

        return natural_widths

    def _compute_column_weights(
        self, cells: List[Cell], num_cols: int
    ) -> List[float]:
        weights = [1.0] * num_cols
        for cell in cells:
            if cell.colspan == 1 and cell.weight > 0:
                weights[cell.col] = max(weights[cell.col], cell.weight)
        return weights

    def _allocate_column_widths(
        self,
        natural_widths: List[float],
        weights: List[float],
        available_width: Optional[float]
    ) -> List[float]:
        num_cols = len(natural_widths)
        if num_cols == 0:
            return []

        total_natural = sum(natural_widths)

        if available_width is None:
            return natural_widths[:]

        if available_width <= 0:
            return [0.0] * num_cols

        if total_natural <= available_width:
            extra = available_width - total_natural
            total_weight = sum(weights)
            if total_weight <= 0:
                extra_per_col = extra / num_cols
                return [w + extra_per_col for w in natural_widths]
            result = []
            for i in range(num_cols):
                stretch = extra * (weights[i] / total_weight)
                result.append(natural_widths[i] + stretch)
            return result
        else:
            scale = available_width / total_natural
            return [w * scale for w in natural_widths]

    def _compute_row_heights(
        self,
        cells: List[Cell],
        column_widths: List[float],
        occupancy: List[List[Optional[Cell]]],
        num_rows: int
    ) -> Tuple[List[float], Dict[int, Tuple[float, List[str]]]]:
        row_heights = [0.0] * num_rows
        cell_height_map: Dict[int, Tuple[float, List[str]]] = {}

        for cell in cells:
            col_start = cell.col
            col_end = cell.col + cell.colspan
            cell_width = sum(column_widths[col_start:col_end])
            wrapped = self._wrap_text(
                cell.content, cell_width, cell.font_size, cell.padding_x)
            num_lines = len(wrapped)
            cell_height = (
                num_lines * cell.font_size * cell.line_height +
                2 * cell.padding_y
            )
            cell_height_map[id(cell)] = (cell_height, wrapped)

            if cell.rowspan == 1:
                r = cell.row
                if r < num_rows:
                    row_heights[r] = max(row_heights[r], cell_height)

        multi_row_cells = [c for c in cells if c.rowspan > 1]
        for _ in range(3):
            changed = False
            for cell in multi_row_cells:
                row_slice = row_heights[cell.row:cell.row + cell.rowspan]
                total_height = sum(row_slice)
                needed = cell_height_map[id(cell)][0]
                if needed > total_height:
                    deficit = needed - total_height
                    extra_per_row = deficit / cell.rowspan
                    for dr in range(cell.rowspan):
                        r = cell.row + dr
                        if r < num_rows:
                            row_heights[r] += extra_per_row
                            changed = True
            if not changed:
                break

        return row_heights, cell_height_map

    def layout(self, cells: List[Cell]) -> TableLayout:
        if not cells:
            return TableLayout(
                width=0.0, height=0.0,
                column_widths=[], row_heights=[],
                layout_cells=[], holes=[],
                num_rows=0, num_cols=0)

        num_rows, num_cols = self._compute_grid_dimensions(cells)
        occupancy, holes = self._build_occupancy_grid(
            cells, num_rows, num_cols)
        natural_widths = self._compute_natural_column_widths(
            cells, num_cols, occupancy)
        weights = self._compute_column_weights(cells, num_cols)
        column_widths = self._allocate_column_widths(
            natural_widths, weights, self.available_width)
        row_heights, cell_height_map = self._compute_row_heights(
            cells, column_widths, occupancy, num_rows)

        col_offsets = [0.0]
        running = 0.0
        for w in column_widths:
            running += w
            col_offsets.append(running)

        row_offsets = [0.0]
        running = 0.0
        for h in row_heights:
            running += h
            row_offsets.append(running)

        layout_cells: List[LayoutCell] = []
        processed_cells: set = set()
        for cell in cells:
            if id(cell) in processed_cells:
                continue
            processed_cells.add(id(cell))

            x = col_offsets[cell.col]
            y = row_offsets[cell.row]
            width = (
                col_offsets[cell.col + cell.colspan] -
                col_offsets[cell.col]
            )
            height = (
                row_offsets[cell.row + cell.rowspan] -
                row_offsets[cell.row]
            )
            _, wrapped = cell_height_map[id(cell)]

            layout_cells.append(LayoutCell(
                cell=cell, x=x, y=y,
                width=width, height=height,
                wrapped_lines=wrapped,
                row=cell.row, col=cell.col))

        total_width = col_offsets[-1]
        total_height = row_offsets[-1]

        return TableLayout(
            width=total_width,
            height=total_height,
            column_widths=column_widths,
            row_heights=row_heights,
            layout_cells=layout_cells,
            holes=holes,
            num_rows=num_rows,
            num_cols=num_cols)


def visualize_layout(layout: TableLayout) -> str:
    lines = []
    lines.append(
        f"Table: {layout.num_rows} rows x {layout.num_cols} cols, "
        f"size={layout.width:.1f}x{layout.height:.1f}")
    lines.append(
        "Column widths: " +
        ", ".join(f"{w:.1f}" for w in layout.column_widths))
    lines.append(
        "Row heights: " +
        ", ".join(f"{h:.1f}" for h in layout.row_heights))
    if layout.holes:
        lines.append(f"Holes (empty cells): {len(layout.holes)}")
    lines.append("")
    lines.append("Layout cells:")
    for lc in sorted(
        layout.layout_cells, key=lambda x: (x.row, x.col)
    ):
        lines.append(
            f"  [{lc.row},{lc.col}] "
            f"pos=({lc.x:.1f},{lc.y:.1f}) "
            f"size={lc.width:.1f}x{lc.height:.1f} "
            f"text='{lc.cell.content}' "
            f"rowspan={lc.cell.rowspan} colspan={lc.cell.colspan} "
            f"lines={lc.wrapped_lines}")
    return "\n".join(lines)
