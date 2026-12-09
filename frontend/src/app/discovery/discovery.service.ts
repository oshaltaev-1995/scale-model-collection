import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from '../core/api-base-url';
import {
  CatalogueItemReference,
  CatalogueManufacturer,
  CatalogueManufacturerGroup,
} from '../core/catalogue.service';

export interface CatalogueDiscovery {
  manufacturers: CatalogueManufacturer[];
  manufacturer_groups?: CatalogueManufacturerGroup[];
  popular_models: CatalogueItemReference[];
  selection: 'favourites' | 'curated' | 'mixed';
}

@Injectable({ providedIn: 'root' })
export class DiscoveryService {
  private readonly http = inject(HttpClient);
  private readonly apiBase = inject(API_BASE_URL);

  getHome(): Observable<CatalogueDiscovery> {
    return this.http.get<CatalogueDiscovery>(`${this.apiBase}/catalogue/discovery`);
  }
}
