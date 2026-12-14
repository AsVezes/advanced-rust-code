~~~{.rust .reader-file data-path="src/schema.rs"}
/// An ordered vocabulary for a record. It does not parse values.
pub trait RecordSchema {
    const FIELDS: &'static [&'static str];
}

impl RecordSchema for crate::Reading {
    const FIELDS: &'static [&'static str] = &["sensor", "value"];
}

#[cfg(all(test, feature = "derive"))]
mod tests {
    use super::*;

    #[derive(crate::RecordSchema)]
    #[allow(dead_code)]
    struct Derived<'a, T>
    where
        T: 'a,
    {
        sensor: &'a str,
        #[record(rename = "value")]
        raw_value: T,
    }

    #[test]
    fn generated_descriptor_matches_handwritten_descriptor() {
        assert_eq!(Derived::<i32>::FIELDS, crate::Reading::FIELDS);
    }
}
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
mod schema;
pub use schema::RecordSchema;

#[cfg(feature = "derive")]
extern crate self as sensor_ingest;
#[cfg(feature = "derive")]
pub use sensor_ingest_macros::RecordSchema;
~~~

~~~{.toml .reader-file data-path="Cargo.toml"}
[package]
name = "sensor-ingest"
version = "0.1.0"
edition = "2024"
publish = false

[features]
default = ["reporting"]
reporting = []
derive = ["dep:sensor-ingest-macros"]

[dependencies]
sensor-ingest-macros = { path = "macros", optional = true }

[workspace]
members = ["macros"]
~~~

~~~{.toml .reader-file data-path="macros/Cargo.toml"}
[package]
name = "sensor-ingest-macros"
version = "0.1.0"
edition = "2024"
publish = false

[lib]
proc-macro = true

[dependencies]
proc-macro-crate = "=3.5.0"
proc-macro2 = "=1.0.107"
quote = "=1.0.47"
syn = { version = "=2.0.119", features = ["full"] }
~~~

~~~{.rust .reader-file data-path="macros/src/lib.rs"}
#![forbid(unsafe_code)]

use std::collections::HashSet;

use proc_macro::TokenStream;
use proc_macro_crate::{FoundCrate, crate_name};
use quote::quote;
use syn::{
    Data, DeriveInput, Error, Fields, Ident, LitStr, Result, parse_macro_input,
};

#[proc_macro_derive(RecordSchema, attributes(record))]
pub fn record_schema(input: TokenStream) -> TokenStream {
    let item = parse_macro_input!(input as DeriveInput);
    expand_schema(item)
        .unwrap_or_else(Error::into_compile_error)
        .into()
}

fn expand_schema(item: DeriveInput) -> Result<proc_macro2::TokenStream> {
    let name = &item.ident;
    if let Some(attr) = item
        .attrs
        .iter()
        .find(|attr| attr.path().is_ident("record"))
    {
        return Err(Error::new_spanned(
            attr,
            "record helper belongs on a named field",
        ));
    }
    let fields = match &item.data {
        Data::Struct(item) => match &item.fields {
            Fields::Named(fields) => &fields.named,
            _ => return Err(Error::new_spanned(name, "expected a named-field struct")),
        },
        _ => return Err(Error::new_spanned(name, "expected a named-field struct")),
    };
~~~

~~~{.rust .reader-file data-path="macros/src/lib.rs"}
    let mut seen = HashSet::new();
    let mut labels = Vec::new();
    for field in fields {
        let ident = field.ident.as_ref().expect("named field");
        let mut label = None;
        for attr in field
            .attrs
            .iter()
            .filter(|attr| attr.path().is_ident("record"))
        {
            let mut occurrence = None;
            attr.parse_nested_meta(|meta| {
                if !meta.path.is_ident("rename") {
                    return Err(meta.error("expected rename = \"...\""));
                }
                if label.is_some() || occurrence.is_some() {
                    return Err(meta.error("duplicate rename"));
                }
                occurrence = Some(meta.value()?.parse::<LitStr>()?);
                Ok(())
            })?;
            label = Some(
                occurrence.ok_or_else(|| Error::new_spanned(attr, "expected rename = \"...\""))?,
            );
        }
        let label = label.unwrap_or_else(|| LitStr::new(&ident.to_string(), ident.span()));
        if label.value().is_empty() {
            return Err(Error::new_spanned(&label, "empty field label"));
        }
        insert_unique_label(&mut seen, &label)?;
        labels.push(label);
    }
~~~

~~~{.rust .reader-file data-path="macros/src/lib.rs"}
    let root = match crate_name("sensor-ingest")
        .map_err(|error| Error::new_spanned(name, error.to_string()))?
    {
        FoundCrate::Itself => quote!(::sensor_ingest),
        FoundCrate::Name(name) => {
            let ident = syn::parse_str::<Ident>(&name)
                .or_else(|_| syn::parse_str::<Ident>(&format!("r#{name}")))
                .map_err(|_| {
                    Error::new_spanned(&item.ident, "dependency alias is not a Rust identifier")
                })?;
            quote!(::#ident)
        }
    };
    let (impl_generics, ty_generics, where_clause) = item.generics.split_for_impl();
    Ok(quote! {
        impl #impl_generics #root::RecordSchema for #name #ty_generics #where_clause {
            const FIELDS: &'static [&'static str] = &[#(#labels),*];
        }
    })
}

fn insert_unique_label(seen: &mut HashSet<String>, label: &LitStr) -> Result<()> {
    if seen.insert(label.value()) {
        Ok(())
    } else {
        Err(Error::new_spanned(label, "duplicate field label"))
    }
}
~~~

~~~rust
use sensor_ingest::{Reading, RecordSchema};

#[derive(RecordSchema)]
#[allow(dead_code)]
struct Borrowed<'a, T>
where
    T: 'a,
{
    sensor: &'a str,
    #[record(rename = "value")]
    raw: T,
}

fn main() {
    assert_eq!(Borrowed::<i32>::FIELDS, Reading::FIELDS);
}
~~~

~~~rust,compile_fail,expected a named-field struct
use sensor_ingest::RecordSchema;

#[derive(RecordSchema)]
struct Unnamed(u32);

fn main() {}
~~~

~~~rust,compile_fail,duplicate field label
use sensor_ingest::RecordSchema;

#[derive(RecordSchema)]
struct Pair {
    #[record(rename = "reading")]
    first: u8,
    #[record(rename = "reading")]
    second: u16,
}

fn main() {}
~~~

~~~rust,compile_fail,record helper belongs on a named field
use sensor_ingest::RecordSchema;

#[derive(RecordSchema)]
#[record(rename = "changed")]
struct Record {
    field: u16,
}

fn main() {}
~~~

~~~rust,compile_fail,expected rename =
use sensor_ingest::RecordSchema;

#[derive(RecordSchema)]
struct Record {
    #[record()]
    field: u16,
}

fn main() {}
~~~
