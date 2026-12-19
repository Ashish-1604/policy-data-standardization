def standardize_file(path, mapping_path="config/mapping.json"):
    """Map CSV columns to standard fields and preserve unmapped values."""
    path = Path(path)
    source = pd.read_csv(path, dtype=str, keep_default_na=False)
    lookup = load_mapping(mapping_path)

    result = pd.DataFrame("", index=source.index, columns=STANDARD_COLUMNS)
    extra_info_by_row = [{} for _ in range(len(source))]

    for source_column in source.columns:
        standard_field = lookup.get(normalize(source_column))

        if standard_field:
            result[standard_field] = source[source_column]
        else:
            print(f"Unmapped column: {source_column}")
            for row_number, value in enumerate(source[source_column].tolist()):
                extra_info_by_row[row_number][source_column] = value

    result["region"] = detect_region(path.name)
    result["source_file"] = path.name
    result["extra_info"] = [
        json.dumps(row_extra, ensure_ascii=False) if row_extra else ""
        for row_extra in extra_info_by_row
    ]

    return result[STANDARD_COLUMNS]