from marine_zones.place_labels import choose_label_placement, label_box_bounds, label_fits_extent


def test_gordons_bay_near_right_edge_uses_right_alignment():
    # False Bay–like extent (metres, Web Mercator order of magnitude).
    extent = (2_040_000.0, -4_015_000.0, 2_090_000.0, -3_975_000.0)
    x = extent[2] - 8_000.0
    y = (extent[1] + extent[3]) / 2
    placement = choose_label_placement(x, y, "Gordon's Bay", extent, prefer_ha="left")
    assert placement is not None
    assert placement.ha == "right"
    box_w = 12_000.0
    box_h = 4_000.0
    x0, y0, x1, y1 = label_box_bounds(placement.text_x, placement.text_y, box_w, box_h, placement.ha, placement.va)
    assert label_fits_extent(x0, y0, x1, y1, extent)


def test_chosen_placement_stays_inside_extent():
    extent = (0.0, 0.0, 100.0, 100.0)
    placement = choose_label_placement(99.0, 99.0, "Gordon's Bay", extent, prefer_ha="left")
    assert placement is not None
    from marine_zones.place_labels import estimate_label_box_data

    box_w, box_h = estimate_label_box_data(extent, "Gordon's Bay")
    x0, y0, x1, y1 = label_box_bounds(placement.text_x, placement.text_y, box_w, box_h, placement.ha, placement.va)
    assert label_fits_extent(x0, y0, x1, y1, extent)
